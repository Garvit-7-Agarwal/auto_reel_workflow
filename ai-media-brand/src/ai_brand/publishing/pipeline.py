"""Safe approval, IST scheduling, duplicate prevention, and Reels publishing workflow."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ai_brand.config import Settings
from ai_brand.db import Database
from ai_brand.models import (
    PublicationRecord,
    PublicationStatus,
    VideoBuildRecord,
    VideoScriptRecord,
    VideoStatus,
)
from ai_brand.publishing.meta_client import MetaAPIError, MetaGraphClient
from ai_brand.publishing.scheduler import IST, compute_next_ist_slots
from ai_brand.video.qa_inspector import VideoQAReport


def format_instagram_caption(script: VideoScriptRecord) -> str:
    """Combine Instagram caption, hashtags, and source link within Meta's 2,200-char limit."""
    base = script.payload.instagram_caption.strip()
    tags = " ".join(script.payload.hashtags[:10]).strip()
    sources = "Source: " + ", ".join(script.payload.source_references[:2])
    parts = [base]
    if tags and tags not in base:
        parts.append(tags)
    if script.payload.source_references and script.payload.source_references[0] not in base:
        parts.append(sources)
    return "\n\n".join(parts)[:2200]


def approve_video(db: Database, topic_key_prefix: str) -> VideoBuildRecord:
    """Mark a QA-passed video as APPROVED for scheduling/publishing."""
    video = _find_video_by_prefix(db, topic_key_prefix)
    qa = VideoQAReport.model_validate_json(video.qa_json)
    if not qa.passed:
        raise ValueError(f"Cannot approve {video.topic_key}: QA failed ({qa.issues}).")
    db.update_video_status(video.topic_key, VideoStatus.APPROVED)
    video.status = VideoStatus.APPROVED
    return video


def reject_video(db: Database, topic_key_prefix: str) -> VideoBuildRecord:
    """Mark a video as REJECTED so it is never published."""
    video = _find_video_by_prefix(db, topic_key_prefix)
    db.update_video_status(video.topic_key, VideoStatus.REJECTED)
    video.status = VideoStatus.REJECTED
    return video


def schedule_approved_videos(settings: Settings, db: Database) -> list[PublicationRecord]:
    """Assign future IST publishing slots to APPROVED videos not yet scheduled/published."""
    existing = db.list_publications(limit=100)
    occupied = {
        p.scheduled_for_ist.astimezone(IST).isoformat()
        for p in existing
        if p.scheduled_for_ist is not None
    }
    already_tracked = {p.topic_key for p in existing}

    approved = [
        v
        for v in db.list_videos(limit=50)
        if v.status == VideoStatus.APPROVED and v.topic_key not in already_tracked
    ]
    if not approved:
        return []

    slots = compute_next_ist_slots(
        count=len(approved),
        slots_hhmm=settings.ist_publish_slots,
        occupied_iso_set=occupied,
    )
    created: list[PublicationRecord] = []
    now = datetime.now(timezone.utc)
    for video, slot_ist in zip(approved, slots):
        script = db.get_script(video.topic_key)
        caption = format_instagram_caption(script) if script else ""
        rec = PublicationRecord(
            topic_key=video.topic_key,
            status=PublicationStatus.SCHEDULED,
            scheduled_for_ist=slot_ist,
            caption=caption,
            created_at=now,
            updated_at=now,
        )
        db.save_publication(rec)
        created.append(rec)
    return created


def publish_reel(
    settings: Settings,
    db: Database,
    topic_key_prefix: str,
    public_video_url: str = "",
    live: bool = False,
    meta_client: MetaGraphClient | None = None,
) -> PublicationRecord:
    """Validate safety gates and either dry-run or publish via official Meta Graph API."""
    video = _find_video_by_prefix(db, topic_key_prefix)
    topic = db.get_topic(video.topic_key)
    script = db.get_script(video.topic_key)
    if topic is None or script is None:
        raise ValueError(f"Topic or script missing for {video.topic_key}.")

    # Gate 1: Duplicate publishing protection
    existing_pub = db.get_publication(video.topic_key)
    if existing_pub is not None and existing_pub.status == PublicationStatus.PUBLISHED:
        raise ValueError(
            f"Duplicate blocked: {video.topic_key} already published as {existing_pub.ig_media_id}."
        )

    # Gate 2: Must be APPROVED and QA-passed
    if video.status != VideoStatus.APPROVED:
        raise ValueError(
            f"Video {video.topic_key} has status '{video.status.value}'. Approve it first."
        )
    qa = VideoQAReport.model_validate_json(video.qa_json)
    if not qa.passed:
        raise ValueError(f"Video {video.topic_key} failed QA: {qa.issues}")

    # Gate 3: Stale breaking-news guard (exempt evergreen IT Placement categories)
    evergreen_categories = {
        "dsa_coding",
        "ai_ml",
        "system_design",
        "software_dev",
        "cs_fundamentals",
        "placement_prep",
    }
    if topic.published_at is not None and topic.category.value not in evergreen_categories:
        pub_dt = (
            topic.published_at
            if topic.published_at.tzinfo
            else topic.published_at.replace(tzinfo=timezone.utc)
        )
        age_days = (datetime.now(timezone.utc) - pub_dt).total_seconds() / 86400.0
        if age_days > settings.max_topic_age_days:
            raise ValueError(
                f"Blocked outdated news ({age_days:.1f} days old > {settings.max_topic_age_days})."
            )

    # Gate 4: Daily IST publishing limit check
    today_ist = datetime.now(IST).strftime("%Y-%m-%d")
    published_today = db.count_published_on_ist_date(today_ist)
    if published_today >= settings.daily_video_target:
        raise ValueError(
            f"Daily IST target reached ({published_today}/{settings.daily_video_target})."
        )

    # Gate 5: Verify local MP4 exists unless hosted remotely on HTTPS for cloud publishing
    mp4 = Path(video.mp4_path)
    if not mp4.exists() and not public_video_url.startswith("https://"):
        raise ValueError(f"Rendered MP4 not found on disk: {mp4}")

    caption = format_instagram_caption(script)
    now = datetime.now(timezone.utc)

    # Safe Approval / Dry-Run Mode
    if not live or not settings.auto_publish_enabled:
        rec = PublicationRecord(
            topic_key=video.topic_key,
            status=PublicationStatus.DRY_RUN_PASSED,
            scheduled_for_ist=existing_pub.scheduled_for_ist if existing_pub else None,
            caption=caption,
            public_video_url=public_video_url or "dry-run://local-mp4-verified",
            created_at=existing_pub.created_at if existing_pub else now,
            updated_at=now,
        )
        db.save_publication(rec)
        return rec

    # Live Official Meta Graph API Mode
    if not public_video_url.startswith("https://"):
        raise ValueError(
            "Live Meta Graph API publishing requires a publicly reachable HTTPS video_url."
        )

    client = meta_client or MetaGraphClient(
        access_token=settings.meta_access_token,
        ig_user_id=settings.meta_ig_user_id,
        api_version=settings.meta_graph_api_version,
    )

    try:
        container_id = client.create_reels_container(
            video_url=public_video_url,
            caption=caption,
            share_to_feed=True,
        )
        db.save_publication(
            PublicationRecord(
                topic_key=video.topic_key,
                status=PublicationStatus.CONTAINER_CREATED,
                scheduled_for_ist=existing_pub.scheduled_for_ist if existing_pub else None,
                caption=caption,
                public_video_url=public_video_url,
                ig_container_id=container_id,
                created_at=existing_pub.created_at if existing_pub else now,
                updated_at=datetime.now(timezone.utc),
            )
        )
        client.wait_for_container_ready(container_id)
        media_id = client.publish_container(container_id)
        details = client.get_media_details(media_id)
        pub_ts = datetime.now(IST)
        rec = PublicationRecord(
            topic_key=video.topic_key,
            status=PublicationStatus.PUBLISHED,
            scheduled_for_ist=existing_pub.scheduled_for_ist if existing_pub else None,
            caption=caption,
            public_video_url=public_video_url,
            ig_container_id=container_id,
            ig_media_id=media_id,
            permalink=str(details.get("permalink", "")),
            published_at=pub_ts,
            created_at=existing_pub.created_at if existing_pub else now,
            updated_at=datetime.now(timezone.utc),
        )
        db.save_publication(rec)
        db.update_video_status(video.topic_key, VideoStatus.PUBLISHED)
        return rec
    except MetaAPIError as exc:
        rec = PublicationRecord(
            topic_key=video.topic_key,
            status=PublicationStatus.FAILED,
            scheduled_for_ist=existing_pub.scheduled_for_ist if existing_pub else None,
            caption=caption,
            public_video_url=public_video_url,
            error_message=str(exc),
            created_at=existing_pub.created_at if existing_pub else now,
            updated_at=datetime.now(timezone.utc),
        )
        db.save_publication(rec)
        raise


def publish_due_reels(settings: Settings, db: Database) -> dict[str, object]:
    """Publish all scheduled Reels whose IST slot is due when auto-publishing is active."""
    ctrl = db.get_system_controls()
    if ctrl.paused:
        return {"published": 0, "skipped": "paused", "published_keys": [], "errors": []}
    if not (settings.auto_publish_enabled or ctrl.auto_publish_enabled):
        return {"published": 0, "skipped": "auto_publish_disabled", "published_keys": [], "errors": []}

    settings.auto_publish_enabled = True
    now_ist = datetime.now(IST)
    today_ist = now_ist.strftime("%Y-%m-%d")
    published_today = db.count_published_on_ist_date(today_ist)
    all_pubs = db.list_publications(limit=50)
    occupied_slots = {
        p.scheduled_for_ist.astimezone(IST).isoformat()
        for p in all_pubs
        if p.status == PublicationStatus.SCHEDULED and p.scheduled_for_ist is not None
    }
    due_pubs = [
        pub for pub in all_pubs
        if pub.status == PublicationStatus.SCHEDULED
        and pub.scheduled_for_ist is not None
        and pub.scheduled_for_ist.astimezone(IST) <= now_ist
    ]

    published_keys: list[str] = []
    deferred_keys: list[str] = []
    errors: list[str] = []
    for pub in due_pubs:
        # Defer cleanly to the next available future IST slot if today's cap is reached
        if published_today >= settings.daily_video_target:
            tomorrow_ref = now_ist.replace(hour=23, minute=59, second=0, microsecond=0)
            next_slots = compute_next_ist_slots(
                count=1,
                slots_hhmm=tuple(ctrl.ist_publish_slots),
                occupied_iso_set=occupied_slots,
                now_ist=tomorrow_ref,
            )
            if next_slots:
                new_slot = next_slots[0]
                occupied_slots.add(new_slot.isoformat())
                deferred = pub.model_copy(
                    update={
                        "scheduled_for_ist": new_slot,
                        "updated_at": datetime.now(timezone.utc),
                    }
                )
                db.save_publication(deferred)
                deferred_keys.append(pub.topic_key)
                db.add_log(
                    "publishing",
                    f"Deferred due Reel {pub.topic_key} to {new_slot.strftime('%Y-%m-%d %H:%M IST')} "
                    f"(daily IST cap {published_today}/{settings.daily_video_target} reached).",
                )
            continue

        url = pub.public_video_url
        if not url.startswith("https://") and settings.s3_public_base_url.strip():
            url = f"{settings.s3_public_base_url.rstrip('/')}/reels/{pub.topic_key}.mp4"
        try:
            rec = publish_reel(
                settings=settings,
                db=db,
                topic_key_prefix=pub.topic_key,
                public_video_url=url,
                live=True,
            )
            published_keys.append(rec.topic_key)
            published_today += 1
            db.add_log("publishing", f"Auto-published due Reel {rec.topic_key}: {rec.permalink}")
        except ValueError as exc:
            msg = str(exc)
            errors.append(f"{pub.topic_key}: {msg}")
            if (
                "No rendered video found" in msg
                or "Rendered MP4 not found on disk" in msg
                or "Blocked outdated news" in msg
            ):
                failed = pub.model_copy(
                    update={
                        "status": PublicationStatus.FAILED,
                        "error_message": msg,
                        "updated_at": datetime.now(timezone.utc),
                    }
                )
                db.save_publication(failed)
                db.add_log(
                    "publishing",
                    f"Marked {pub.topic_key} FAILED (stopping retry loop): {msg}",
                    level="ERROR",
                )
            else:
                db.add_log("publishing", f"Due publish failed for {pub.topic_key}: {msg}", level="ERROR")
        except Exception as exc:
            errors.append(f"{pub.topic_key}: {exc}")
            db.add_log("publishing", f"Due publish failed for {pub.topic_key}: {exc}", level="ERROR")
    return {
        "published": len(published_keys),
        "deferred": len(deferred_keys),
        "due_checked": len(due_pubs),
        "published_keys": published_keys,
        "deferred_keys": deferred_keys,
        "errors": errors,
    }


def _find_video_by_prefix(db: Database, prefix: str) -> VideoBuildRecord:
    exact = db.get_video(prefix)
    if exact is not None:
        return exact
    for v in db.list_videos(limit=100):
        if v.topic_key.startswith(prefix):
            return v
    raise ValueError(f"No rendered video found matching '{prefix}'.")
