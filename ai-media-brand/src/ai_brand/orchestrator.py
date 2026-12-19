"""End-to-end 24/7 autonomous cycle runner with pause guards and error isolation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ai_brand.analytics.insights_client import collect_insights_for_published
from ai_brand.cloud.storage import CloudStorageClient
from ai_brand.config import Settings
from ai_brand.db import Database
from ai_brand.models import PublicationStatus, VideoStatus
from ai_brand.notifications import send_notification
from ai_brand.publishing.pipeline import approve_video, publish_reel, schedule_approved_videos
from ai_brand.publishing.scheduler import IST
from ai_brand.research.pipeline import run_discovery_pipeline
from ai_brand.scripts.pipeline import run_script_generation_batch
from ai_brand.video.pipeline import produce_video_for_topic


def run_autonomous_cycle(
    settings: Settings,
    db: Database,
    live_publish: bool = False,
    max_renders: int | None = None,
    target_topic_key: str | None = None,
) -> dict[str, Any]:
    """Run one safe, idempotent pipeline cycle suitable for cron/cloud workers."""
    controls = db.get_system_controls()
    if controls.paused:
        db.add_log("orchestrator", "Cycle skipped: automation is PAUSED.")
        return {"skipped": True, "reason": "paused"}

    auto_pub_active = bool(controls.auto_publish_enabled or settings.auto_publish_enabled)
    settings.daily_video_target = controls.daily_video_target
    settings.ist_publish_slots = tuple(controls.ist_publish_slots)
    settings.auto_publish_enabled = auto_pub_active

    report: dict[str, Any] = {
        "skipped": False,
        "discovered_selected": 0,
        "scripts_generated": 0,
        "videos_rendered": 0,
        "videos_uploaded": 0,
        "scheduled": 0,
        "published": 0,
        "insights_collected": 0,
        "errors": [],
    }

    # 1. Sync Styles folder down from cloud storage if missing on a stateless worker
    styles_dir = settings.project_root.parent / "Styles folder used in the video"
    if settings.storage_configured and not styles_dir.exists():
        try:
            storage = CloudStorageClient(settings)
            count = storage.download_styles_from_cloud(styles_dir)
            db.add_log("cloud", f"Synced {count} Styles assets from cloud storage.")
        except Exception as exc:
            err = f"Styles sync error: {exc}"
            report["errors"].append(err)
            db.add_log("cloud", err, level="WARNING")

    # 2. Discover & select topics
    try:
        summary, _ = run_discovery_pipeline(settings=settings, db=db)
        report["discovered_selected"] = summary.selected_count
        db.add_log(
            "research",
            f"Discovery {summary.run_id}: queued={summary.queued_count}, selected={summary.selected_count}",
        )
    except Exception as exc:
        err = f"Discovery failed: {exc}"
        report["errors"].append(err)
        db.add_log("research", err, level="ERROR")

    # 3. Generate grounded scripts for selected topics
    try:
        scripts = run_script_generation_batch(
            settings=settings,
            db=db,
            limit=controls.daily_video_target,
        )
        report["scripts_generated"] = len(scripts)
    except Exception as exc:
        err = f"Script batch error: {exc}"
        report["errors"].append(err)
        db.add_log("scripts", err, level="ERROR")

    # 4. Render videos for validated scripts without a rendered video (prioritize target_topic_key if set)
    render_cap = max_renders if max_renders is not None else controls.daily_video_target
    rendered_records = []
    candidate_scripts = db.list_scripts(limit=25)
    if target_topic_key:
        target_key = target_topic_key.strip()
        target_script = db.get_script(target_key)
        if target_script is not None:
            candidate_scripts = [target_script] + [s for s in candidate_scripts if s.topic_key != target_key]
    for script in candidate_scripts:
        if len(rendered_records) >= render_cap:
            break
        if not script.validation.passed:
            continue
        if db.get_video(script.topic_key) is not None:
            continue
        topic = db.get_topic(script.topic_key)
        if topic is None:
            continue
        try:
            vrec = produce_video_for_topic(settings=settings, db=db, topic=topic, script=script)
            rendered_records.append(vrec)
            report["videos_rendered"] += 1
        except Exception as exc:
            err = f"Render failed for {script.topic_key}: {exc}"
            report["errors"].append(err)
            db.add_log("video", err, level="ERROR")

    # 5. Upload rendered MP4s to cloud storage if configured
    uploaded_urls: dict[str, str] = {}
    if settings.storage_configured and rendered_records:
        try:
            storage = CloudStorageClient(settings)
            for vrec in rendered_records:
                from pathlib import Path
                mp4 = Path(vrec.mp4_path)
                if mp4.exists():
                    uploaded_urls[vrec.topic_key] = storage.upload_reel_mp4(mp4, vrec.topic_key)
                    report["videos_uploaded"] += 1
        except Exception as exc:
            err = f"Cloud upload failed: {exc}"
            report["errors"].append(err)
            db.add_log("cloud", err, level="ERROR")

    # 6. Auto-approve QA-passed videos if autonomous live publishing is active, then schedule IST slots
    if live_publish and auto_pub_active:
        for v in db.list_videos(limit=50):
            if v.status == VideoStatus.READY_FOR_APPROVAL:
                try:
                    approve_video(db, v.topic_key)
                    db.add_log("publishing", f"Auto-approved QA-passed Reel {v.topic_key}.")
                except ValueError as exc:
                    db.add_log("publishing", f"Auto-approve skipped {v.topic_key}: {exc}", level="WARNING")

    try:
        scheduled = schedule_approved_videos(settings, db)
        report["scheduled"] = len(scheduled)
    except Exception as exc:
        report["errors"].append(f"Schedule error: {exc}")

    if live_publish and auto_pub_active:
        now_ist = datetime.now(IST)
        for pub in db.list_publications(limit=20):
            if pub.status != PublicationStatus.SCHEDULED:
                continue
            if pub.scheduled_for_ist and pub.scheduled_for_ist.astimezone(IST) <= now_ist:
                url = uploaded_urls.get(pub.topic_key) or pub.public_video_url
                if not url.startswith("https://") and settings.s3_public_base_url.strip():
                    url = f"{settings.s3_public_base_url.rstrip('/')}/reels/{pub.topic_key}.mp4"
                try:
                    publish_reel(
                        settings=settings,
                        db=db,
                        topic_key_prefix=pub.topic_key,
                        public_video_url=url,
                        live=True,
                    )
                    report["published"] += 1
                except Exception as exc:
                    err = f"Live publish failed for {pub.topic_key}: {exc}"
                    report["errors"].append(err)
                    db.add_log("publishing", err, level="ERROR")

    # 7. Collect Phase 6 Analytics Insights
    try:
        ins = collect_insights_for_published(settings, db)
        report["insights_collected"] = len(ins)
    except Exception as exc:
        report["errors"].append(f"Insights error: {exc}")

    # 8. Keep cloud storage under $0 free-tier caps by removing old published or failed MP4s
    if settings.storage_configured:
        try:
            cleaned = CloudStorageClient(settings).cleanup_stale_reels(db)
            if cleaned:
                db.add_log("cloud", f"Cleaned up {cleaned} old/failed MP4(s) from cloud storage.")
        except Exception as exc:
            db.add_log("cloud", f"Cloud MP4 cleanup skipped: {exc}", level="WARNING")

    # 9. Notify user if webhook configured
    if settings.notify_webhook_url.strip():
        level = "WARNING" if report["errors"] else "INFO"
        send_notification(
            settings.notify_webhook_url,
            "AI Media Brand Cycle Complete",
            f"Rendered={report['videos_rendered']}, Scheduled={report['scheduled']}, Published={report['published']}, Errors={len(report['errors'])}",
            level=level,
        )

    db.add_log("orchestrator", f"Cycle finished at {datetime.now(timezone.utc).isoformat()}: {report}")
    return report


def get_launch_readiness(settings: Settings, db: Database) -> dict[str, Any]:
    """Audit credentials, storage, approved Reels, and safety locks without publishing."""
    controls = db.get_system_controls()
    videos = db.list_videos(limit=100)
    approved = [v for v in videos if v.status == VideoStatus.APPROVED]
    waiting = [v for v in videos if v.status == VideoStatus.READY_FOR_APPROVAL]
    checks = {
        "gemini_api_key": bool(settings.gemini_api_key.strip()),
        "cloud_postgres": settings.is_postgres,
        "cloud_storage_r2_s3": settings.storage_configured and bool(settings.s3_public_base_url.strip()),
        "meta_graph_credentials": bool(settings.meta_access_token.strip() and settings.meta_ig_user_id.strip()),
        "dashboard_password": bool(settings.dashboard_password.strip()),
        "approved_reels_ready": len(approved) > 0,
    }
    return {
        "checks": checks,
        "ready_for_24x7_cloud": all(
            checks[k] for k in ("gemini_api_key", "cloud_postgres", "cloud_storage_r2_s3", "dashboard_password")
        ),
        "ready_for_controlled_live_publish": all(
            checks[k] for k in ("cloud_storage_r2_s3", "meta_graph_credentials", "approved_reels_ready")
        ),
        "safe_approval_mode": not (settings.auto_publish_enabled or controls.auto_publish_enabled),
        "approved_count": len(approved),
        "waiting_approval_count": len(waiting),
        "paused": controls.paused,
    }
