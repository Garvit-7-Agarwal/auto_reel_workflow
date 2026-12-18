"""S3-compatible Cloud Storage client (Cloudflare R2 / Supabase Storage / GCS S3-interop)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import boto3

from ai_brand.config import Settings


class CloudStorageClient:
    """Uploads/downloads curated Styles assets and rendered Reels preserving folder structure."""

    def __init__(self, settings: Settings, s3_client: Any | None = None) -> None:
        if not settings.storage_configured and s3_client is None:
            raise ValueError(
                "Cloud storage requires S3_BUCKET, S3_ACCESS_KEY_ID, and S3_SECRET_ACCESS_KEY."
            )
        self.bucket = settings.s3_bucket
        self.public_base_url = settings.s3_public_base_url.rstrip("/")
        if s3_client is not None:
            self.client = s3_client
        else:
            kwargs: dict[str, Any] = {
                "service_name": "s3",
                "aws_access_key_id": settings.s3_access_key_id,
                "aws_secret_access_key": settings.s3_secret_access_key,
                "region_name": settings.s3_region or "auto",
            }
            if settings.s3_endpoint_url.strip():
                kwargs["endpoint_url"] = settings.s3_endpoint_url.strip()
            self.client = boto3.client(**kwargs)

    def _existing_key_sizes(self, prefix: str) -> dict[str, int]:
        """Best-effort map of existing S3 keys to byte sizes for idempotent sync."""
        sizes: dict[str, int] = {}
        try:
            paginator = self.client.get_paginator("list_objects_v2")
            clean_prefix = prefix.rstrip("/") + "/"
            for page in paginator.paginate(Bucket=self.bucket, Prefix=clean_prefix):
                for obj in page.get("Contents", []):
                    if "Key" in obj and "Size" in obj:
                        sizes[str(obj["Key"])] = int(obj["Size"])
        except Exception:
            pass
        return sizes

    def sync_styles_to_cloud(self, styles_dir: Path, prefix: str = "styles") -> int:
        """Upload local Styles folder to cloud object storage preserving subpaths."""
        if not styles_dir.exists():
            raise FileNotFoundError(f"Styles folder not found: {styles_dir}")
        is_supabase = "supabase" in getattr(self.client, "_endpoint", None).__str__().lower()
        existing = self._existing_key_sizes(prefix)
        uploaded = 0
        for path in sorted(styles_dir.rglob("*")):
            if not path.is_file() or path.name.startswith("."):
                continue
            size_bytes = path.stat().st_size
            if is_supabase and size_bytes > int(49.5 * 1024 * 1024):
                print(
                    f"[sync-styles] Skipping oversized file for Supabase free tier "
                    f"({size_bytes / (1024 * 1024):.1f} MB > 49.5 MB): {path.name}"
                )
                continue
            rel = path.relative_to(styles_dir).as_posix()
            key = f"{prefix.rstrip('/')}/{rel}"
            if existing.get(key) == size_bytes:
                continue
            try:
                self.client.upload_file(str(path), self.bucket, key)
                uploaded += 1
            except Exception as exc:
                msg = str(exc)
                if "EntityTooLarge" in msg or "413" in msg or "maximum allowed size" in msg.lower():
                    print(f"[sync-styles] Skipping file exceeding storage limit: {path.name}")
                    continue
                raise
        return uploaded

    def download_styles_from_cloud(self, target_dir: Path, prefix: str = "styles") -> int:
        """Download synced Styles assets onto a stateless cloud worker."""
        target_dir.mkdir(parents=True, exist_ok=True)
        paginator = self.client.get_paginator("list_objects_v2")
        downloaded = 0
        clean_prefix = prefix.rstrip("/") + "/"
        for page in paginator.paginate(Bucket=self.bucket, Prefix=clean_prefix):
            for obj in page.get("Contents", []):
                key = str(obj["Key"])
                rel = key[len(clean_prefix) :]
                if not rel:
                    continue
                dest = target_dir / rel
                if dest.exists():
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                self.client.download_file(self.bucket, key, str(dest))
                downloaded += 1
        return downloaded

    def upload_reel_mp4(self, mp4_path: Path, topic_key: str) -> str:
        """Upload a rendered Reel MP4 and return its public HTTPS URL (or s3:// URI)."""
        key = f"reels/{topic_key}.mp4"
        self.client.upload_file(
            str(mp4_path),
            self.bucket,
            key,
            ExtraArgs={"ContentType": "video/mp4"},
        )
        if self.public_base_url:
            return f"{self.public_base_url}/{key}"
        return f"s3://{self.bucket}/{key}"

    def delete_reel_mp4(self, topic_key: str) -> bool:
        """Delete a temporary Reel MP4 from cloud object storage."""
        key = f"reels/{topic_key}.mp4"
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False

    def cleanup_stale_reels(self, db: Any, retain_published_hours: int = 48) -> int:
        """Remove failed/rejected or already-published (>48h) MP4s from S3 to save free-tier space."""
        from ai_brand.models import PublicationStatus, VideoStatus

        existing_keys = set(self._existing_key_sizes("reels").keys())
        if not existing_keys:
            return 0
        now = datetime.now(timezone.utc)
        pubs = {p.topic_key: p for p in db.list_publications(limit=100)}
        deleted = 0
        for video in db.list_videos(limit=100):
            key = f"reels/{video.topic_key}.mp4"
            if key not in existing_keys:
                continue
            should_delete = video.status in (VideoStatus.QA_FAILED, VideoStatus.REJECTED)
            pub = pubs.get(video.topic_key)
            if (
                not should_delete
                and pub is not None
                and pub.status == PublicationStatus.PUBLISHED
                and pub.published_at is not None
            ):
                pub_dt = (
                    pub.published_at
                    if pub.published_at.tzinfo
                    else pub.published_at.replace(tzinfo=timezone.utc)
                )
                age_hours = (now - pub_dt).total_seconds() / 3600.0
                should_delete = age_hours >= retain_published_hours
            if should_delete and self.delete_reel_mp4(video.topic_key):
                deleted += 1
        return deleted
