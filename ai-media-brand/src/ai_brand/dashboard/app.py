"""FastAPI backend for the AI Media Brand control dashboard."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel

from ai_brand.analytics.optimizer import compute_strategy_summary
from ai_brand.config import Settings, get_settings
from ai_brand.db import Database
from ai_brand.models import TopicStatus, VideoStatus
from ai_brand.publishing.pipeline import (
    approve_video,
    publish_reel,
    reject_video,
    schedule_approved_videos,
)
from ai_brand.publishing.scheduler import IST
from ai_brand.research.pipeline import run_discovery_pipeline
from ai_brand.scripts.pipeline import run_script_generation_batch
from ai_brand.scripts.validator import validate_script
from ai_brand.video.pipeline import produce_video_for_topic
from ai_brand.video.qa_inspector import VideoQAReport

STATIC_INDEX = Path(__file__).parent / "static" / "index.html"
security = HTTPBasic(auto_error=False)


class ControlsUpdate(BaseModel):
    paused: bool | None = None
    daily_video_target: int | None = None
    auto_publish_enabled: bool | None = None
    ist_publish_slots: list[str] | None = None


class ScriptEditRequest(BaseModel):
    video_title: str
    main_hook: str
    narration: str
    instagram_caption: str
    hashtags: list[str]


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create and configure the Dashboard FastAPI application."""
    app = FastAPI(title="AI Media Brand Control Dashboard", version="0.1.0")

    def _get_settings() -> Settings:
        return custom_settings or get_settings()

    def _get_db(settings: Settings = Depends(_get_settings)) -> Database:
        return Database.from_settings(settings)

    def _require_auth(
        credentials: HTTPBasicCredentials | None = Depends(security),
        settings: Settings = Depends(_get_settings),
    ) -> None:
        pw = settings.dashboard_password.strip()
        if not pw:
            return
        if credentials is None or not secrets.compare_digest(credentials.password, pw):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Dashboard authentication required.",
                headers={"WWW-Authenticate": "Basic"},
            )

    @app.get("/", response_class=HTMLResponse)
    def dashboard_home(_auth: None = Depends(_require_auth)) -> HTMLResponse:
        if not STATIC_INDEX.exists():
            return HTMLResponse("<h1>Dashboard UI missing</h1>", status_code=500)
        return HTMLResponse(STATIC_INDEX.read_text(encoding="utf-8"))

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/overview")
    def overview(
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        controls = db.get_system_controls()
        counts = db.get_counts_by_status()
        scripts = db.list_scripts(limit=200)
        videos = db.list_videos(limit=200)
        pubs = db.list_publications(limit=200)
        today_ist = datetime.now(IST).strftime("%Y-%m-%d")
        published_today = db.count_published_on_ist_date(today_ist)
        waiting_approval = sum(1 for v in videos if v.status == VideoStatus.READY_FOR_APPROVAL)
        approved_count = sum(1 for v in videos if v.status == VideoStatus.APPROVED)

        return {
            "controls": controls.model_dump(mode="json"),
            "topic_counts": counts,
            "scripts_count": len(scripts),
            "videos_count": len(videos),
            "waiting_approval_count": waiting_approval,
            "approved_count": approved_count,
            "publications_count": len(pubs),
            "published_today_ist": published_today,
            "gemini_configured": bool(settings.gemini_api_key.strip()),
            "meta_configured": bool(
                settings.meta_access_token.strip() and settings.meta_ig_user_id.strip()
            ),
            "cost_summary": {
                "estimated_monthly_usd": 0.0,
                "voice_engine": f"{settings.tts_engine} ($0)",
                "llm_tier": "Gemini Free Tier ($0)",
                "renderer": "Remotion + FFmpeg ($0)",
            },
        }

    @app.post("/api/controls")
    def update_controls(
        body: ControlsUpdate,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> dict:
        ctrl = db.get_system_controls()
        if body.paused is not None:
            ctrl.paused = body.paused
        if body.daily_video_target is not None:
            ctrl.daily_video_target = max(1, min(20, body.daily_video_target))
        if body.auto_publish_enabled is not None:
            ctrl.auto_publish_enabled = body.auto_publish_enabled
        if body.ist_publish_slots is not None and body.ist_publish_slots:
            ctrl.ist_publish_slots = body.ist_publish_slots
        ctrl.updated_at = datetime.now(timezone.utc)
        db.save_system_controls(ctrl)
        db.add_log(
            "controls",
            f"Updated controls: paused={ctrl.paused}, target={ctrl.daily_video_target}, auto_publish={ctrl.auto_publish_enabled}",
        )
        return ctrl.model_dump(mode="json")

    @app.get("/api/topics")
    def list_topics(
        status_filter: str | None = None,
        limit: int = 40,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> list[dict]:
        tstatus = TopicStatus(status_filter) if status_filter else None
        items = db.list_topics(status=tstatus, limit=limit)
        return [t.model_dump(mode="json") for t in items]

    @app.get("/api/scripts")
    def list_scripts(
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> list[dict]:
        return [s.model_dump(mode="json") for s in db.list_scripts(limit=50)]

    @app.put("/api/scripts/{topic_key}")
    def edit_script(
        topic_key: str,
        body: ScriptEditRequest,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> dict:
        rec = db.get_script(topic_key)
        if rec is None:
            raise HTTPException(status_code=404, detail="Script not found")
        rec.payload.video_title = body.video_title.strip()
        rec.payload.main_hook = body.main_hook.strip()
        rec.payload.narration = body.narration.strip()
        rec.payload.instagram_caption = body.instagram_caption.strip()
        rec.payload.hashtags = [
            h if h.startswith("#") else f"#{h.lstrip('#')}"
            for h in body.hashtags
            if h.strip()
        ]
        rec.validation = validate_script(
            rec.payload,
            source_text=rec.source_excerpt,
            run_llm_claim_check=False,
        )
        rec.updated_at = datetime.now(timezone.utc)
        db.save_script(rec)
        db.add_log("scripts", f"Edited script {topic_key} via Dashboard.")
        return rec.model_dump(mode="json")

    @app.get("/api/videos")
    def list_videos(
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
        settings: Settings = Depends(_get_settings),
    ) -> list[dict]:
        out = []
        for v in db.list_videos(limit=50):
            topic = db.get_topic(v.topic_key)
            script = db.get_script(v.topic_key)
            qa = VideoQAReport.model_validate_json(v.qa_json)
            row = v.model_dump(mode="json")
            row["title"] = script.payload.video_title if script else (topic.title if topic else v.topic_key)
            row["qa"] = qa.model_dump(mode="json")
            has_remote = bool(settings.s3_public_base_url.strip())
            row["file_exists"] = Path(v.mp4_path).exists() or has_remote
            out.append(row)
        return out

    @app.get("/api/videos/{topic_key}/file")
    def stream_video(
        topic_key: str,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
        settings: Settings = Depends(_get_settings),
    ) -> Response:
        rec = db.get_video(topic_key)
        if rec is None:
            raise HTTPException(status_code=404, detail="Video record not found")
        mp4 = Path(rec.mp4_path)
        if mp4.exists():
            return FileResponse(path=mp4, media_type="video/mp4", filename=mp4.name)
        pub = db.get_publication(topic_key)
        if pub and pub.public_video_url.startswith("https://"):
            return RedirectResponse(url=pub.public_video_url)
        if settings.s3_public_base_url.strip():
            remote_url = f"{settings.s3_public_base_url.rstrip('/')}/reels/{topic_key}.mp4"
            return RedirectResponse(url=remote_url)
        raise HTTPException(status_code=404, detail="MP4 file missing on disk")

    @app.post("/api/videos/{topic_key}/approve")
    def api_approve(
        topic_key: str,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> dict:
        try:
            rec = approve_video(db, topic_key)
            db.add_log("publishing", f"Approved video {rec.topic_key} for scheduling.")
            return rec.model_dump(mode="json")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/videos/{topic_key}/reject")
    def api_reject(
        topic_key: str,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> dict:
        try:
            rec = reject_video(db, topic_key)
            db.add_log("publishing", f"Rejected video {rec.topic_key}.")
            return rec.model_dump(mode="json")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/publications")
    def list_publications(
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> list[dict]:
        return [p.model_dump(mode="json") for p in db.list_publications(limit=50)]

    @app.get("/api/analytics")
    def analytics_summary(
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> dict:
        return compute_strategy_summary(db)

    @app.get("/api/logs")
    def list_logs(
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> list[dict]:
        return [entry.model_dump(mode="json") for entry in db.list_logs(limit=80)]

    @app.post("/api/actions/discover")
    def action_discover(
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        ctrl = db.get_system_controls()
        if ctrl.paused:
            raise HTTPException(status_code=409, detail="Automation is paused.")
        settings.daily_video_target = ctrl.daily_video_target
        summary, _ = run_discovery_pipeline(settings=settings, db=db)
        db.add_log(
            "research",
            f"Discovery run {summary.run_id}: {summary.queued_count} queued, {summary.selected_count} selected.",
        )
        return summary.model_dump(mode="json")

    @app.post("/api/actions/generate-scripts")
    def action_generate_scripts(
        limit: int = 1,
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        ctrl = db.get_system_controls()
        if ctrl.paused:
            raise HTTPException(status_code=409, detail="Automation is paused.")
        recs = run_script_generation_batch(settings=settings, db=db, limit=limit)
        db.add_log("scripts", f"Generated {len(recs)} script(s) from Dashboard.")
        return {"generated": len(recs)}

    @app.post("/api/actions/produce-video/{topic_key}")
    def action_produce_video(
        topic_key: str,
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        ctrl = db.get_system_controls()
        if ctrl.paused:
            raise HTTPException(status_code=409, detail="Automation is paused.")
        topic = db.get_topic(topic_key)
        script = db.get_script(topic_key)
        if topic is None or script is None:
            raise HTTPException(status_code=404, detail="Topic or script not found.")
        rec = produce_video_for_topic(settings=settings, db=db, topic=topic, script=script)
        db.add_log("video", f"Rendered Reel {topic_key} ({rec.status.value}).")
        return rec.model_dump(mode="json")

    @app.post("/api/actions/schedule")
    def action_schedule(
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        ctrl = db.get_system_controls()
        settings.ist_publish_slots = tuple(ctrl.ist_publish_slots)
        scheduled = schedule_approved_videos(settings, db)
        db.add_log("publishing", f"Scheduled {len(scheduled)} approved Reel(s) in IST.")
        return {"scheduled": len(scheduled)}

    @app.post("/api/actions/dry-run/{topic_key}")
    def action_dry_run(
        topic_key: str,
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        try:
            rec = publish_reel(settings=settings, db=db, topic_key_prefix=topic_key, live=False)
            db.add_log("publishing", f"Dry-run passed for {rec.topic_key}.")
            return rec.model_dump(mode="json")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    return app
