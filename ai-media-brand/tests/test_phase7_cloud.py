"""Unit tests for Phase 7 Cloud Storage sync, Webhook notifications, and Autonomous Cycle."""

from datetime import datetime, timezone
from pathlib import Path

import httpx

from ai_brand.cloud.storage import CloudStorageClient
from ai_brand.config import Settings
from ai_brand.db import Database
from ai_brand.models import SystemControls
from ai_brand.notifications import send_notification
from ai_brand.orchestrator import get_launch_readiness, run_autonomous_cycle


class _FakePaginator:
    def __init__(self, keys: list[str]) -> None:
        self._keys = keys

    def paginate(self, Bucket: str, Prefix: str):
        return [{"Contents": [{"Key": k, "Size": 5} for k in self._keys if k.startswith(Prefix)]}]


class _FakeS3:
    def __init__(self) -> None:
        self.uploaded: list[tuple[str, str, str]] = []
        self.downloaded: list[tuple[str, str, str]] = []
        self.deleted: list[tuple[str, str]] = []

    def upload_file(self, filename: str, bucket: str, key: str, ExtraArgs=None) -> None:
        self.uploaded.append((filename, bucket, key))

    def get_paginator(self, name: str) -> _FakePaginator:
        deleted_keys = {k for _, k in self.deleted}
        return _FakePaginator([k for _, _, k in self.uploaded if k not in deleted_keys])

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        Path(filename).write_bytes(b"asset-bytes")
        self.downloaded.append((bucket, key, filename))

    def delete_object(self, Bucket: str, Key: str) -> None:
        self.deleted.append((Bucket, Key))


def test_cloud_storage_sync_preserves_structure(tmp_path: Path) -> None:
    styles = tmp_path / "Styles"
    (styles / "B rolls").mkdir(parents=True)
    (styles / "sound_effects").mkdir(parents=True)
    (styles / "README_FOR_AI_EDITOR.md").write_text("rules", encoding="utf-8")
    (styles / "B rolls" / "clip.mp4").write_bytes(b"video")
    (styles / "sound_effects" / "pop.wav").write_bytes(b"audio")

    settings = Settings(
        _env_file=None,
        project_root=tmp_path,
        s3_bucket="my-bucket",
        s3_access_key_id="key",
        s3_secret_access_key="secret",
        s3_public_base_url="https://cdn.example.com",
    )
    fake_s3 = _FakeS3()
    client = CloudStorageClient(settings, s3_client=fake_s3)

    up_count = client.sync_styles_to_cloud(styles)
    assert up_count == 3
    uploaded_keys = {k for _, _, k in fake_s3.uploaded}
    assert "styles/README_FOR_AI_EDITOR.md" in uploaded_keys
    assert "styles/B rolls/clip.mp4" in uploaded_keys
    assert "styles/sound_effects/pop.wav" in uploaded_keys

    restored = tmp_path / "RestoredStyles"
    dl_count = client.download_styles_from_cloud(restored)
    assert dl_count == 3
    assert (restored / "B rolls" / "clip.mp4").exists()

    mp4 = tmp_path / "reel.mp4"
    mp4.write_bytes(b"mp4")
    url = client.upload_reel_mp4(mp4, "topic123")
    assert url == "https://cdn.example.com/reels/topic123.mp4"
    assert client.delete_reel_mp4("topic123") is True
    assert ("my-bucket", "reels/topic123.mp4") in fake_s3.deleted


def test_notification_webhook_and_paused_cycle(tmp_path: Path) -> None:
    received = []

    def handler(request: httpx.Request) -> httpx.Response:
        received.append(request.content.decode("utf-8"))
        return httpx.Response(204)

    mock_http = httpx.Client(transport=httpx.MockTransport(handler))
    ok = send_notification(
        "https://hooks.example.com/test",
        "Test Alert",
        "Cycle complete",
        client=mock_http,
    )
    assert ok is True
    assert len(received) == 1

    db_path = tmp_path / "cycle.db"
    settings = Settings(
        _env_file=None,
        project_root=tmp_path,
        database_url=f"sqlite:///{db_path}",
    )
    db = Database.from_settings(settings)
    db.save_system_controls(SystemControls(paused=True, updated_at=datetime.now(timezone.utc)))

    res = run_autonomous_cycle(settings=settings, db=db)
    assert res["skipped"] is True
    assert res["reason"] == "paused"

    readiness = get_launch_readiness(settings, db)
    assert readiness["safe_approval_mode"] is True
    assert readiness["ready_for_controlled_live_publish"] is False
    assert readiness["checks"]["meta_graph_credentials"] is False

    noisy = Settings(
        _env_file=None,
        project_root=tmp_path,
        database_url=f"sqlite:///{db_path}\n",
        s3_region=" eu-central-1\n",
    )
    assert noisy.database_url.endswith(".db")
    assert noisy.s3_region == "eu-central-1"
