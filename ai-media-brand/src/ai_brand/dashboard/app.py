"""FastAPI backend for the AI Media Brand control dashboard."""

from __future__ import annotations

import secrets
import shutil
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, status
import httpx
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel

from ai_brand.analytics.insights_client import collect_insights_for_published
from ai_brand.analytics.optimizer import compute_strategy_summary
from ai_brand.analytics.strategy_engine import (
    build_content_calendar,
    compute_ai_strategy,
    save_manual_priorities,
)
from ai_brand.cloud.storage import CloudStorageClient
from ai_brand.config import Settings, get_settings
from ai_brand.db import Database
from ai_brand.models import PublicationStatus, TopicStatus, VideoStatus
from ai_brand.publishing.pipeline import (
    approve_video,
    publish_due_reels,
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


class PrioritiesUpdateRequest(BaseModel):
    weights: dict[str, float]


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create and configure the Dashboard FastAPI application."""
    app = FastAPI(title="AI Media Brand Control Dashboard", version="0.1.0")
    db_cache: dict[str, Database] = {}
    publish_lock = threading.Lock()

    def _get_settings() -> Settings:
        return custom_settings or get_settings()

    def _get_db(settings: Settings = Depends(_get_settings)) -> Database:
        key = settings.database_url if settings.is_postgres else str(settings.sqlite_path)
        db = db_cache.get(key)
        if db is None:
            db = Database.from_settings(settings)
            db_cache[key] = db
        return db

    def _start_builtin_scheduler() -> None:
        """Built-in 5-minute backup scheduler so missed GitHub Actions crons never stall Reels."""
        if custom_settings is not None:
            return

        def _loop() -> None:
            time.sleep(20)
            while True:
                try:
                    settings = _get_settings()
                    if settings.meta_access_token.strip() and settings.meta_ig_user_id.strip():
                        if publish_lock.acquire(blocking=False):
                            try:
                                db = _get_db(settings)
                                res = publish_due_reels(settings, db)
                                if res.get("published"):
                                    collect_insights_for_published(settings, db)
                            finally:
                                publish_lock.release()
                except Exception:
                    pass
                time.sleep(300)

        threading.Thread(target=_loop, daemon=True, name="ig-due-scheduler").start()

    _start_builtin_scheduler()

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

    @app.get("/api/strategy")
    def get_strategy(
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> dict:
        return compute_ai_strategy(db)

    @app.post("/api/strategy/priorities")
    def update_strategy_priorities(
        body: PrioritiesUpdateRequest,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> dict:
        updated = save_manual_priorities(db, body.weights)
        return {"status": "saved", "weights": updated, "strategy": compute_ai_strategy(db)}

    @app.get("/api/calendar")
    def get_calendar(
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> list[dict]:
        return build_content_calendar(db)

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
            "github_dispatch_configured": bool(settings.github_token.strip()),
            "github_workflow_url": (
                f"https://github.com/{settings.github_repo}/actions/workflows/{settings.github_workflow_file}"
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

    PLACEMENT_CAT_VALUES = {
        "dsa_coding", "system_design", "ai_ml", "software_dev", "cs_fundamentals", "placement_prep",
    }

    @app.get("/api/topics")
    def list_topics(
        status_filter: str | None = None,
        limit: int = 40,
        placement_only: bool = False,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> list[dict]:
        tstatus = TopicStatus(status_filter) if status_filter else None
        items = db.list_topics(status=tstatus, limit=max(limit, 250) if placement_only else limit)
        if placement_only:
            items = [t for t in items if t.category.value in PLACEMENT_CAT_VALUES][:limit]
        return [t.model_dump(mode="json") for t in items]

    @app.get("/api/scripts")
    def list_scripts(
        placement_only: bool = False,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> list[dict]:
        scripts = db.list_scripts(limit=100)
        if placement_only:
            t_map = {t.topic_key: t for t in db.list_topics(limit=500)}
            scripts = [
                s for s in scripts
                if (t := t_map.get(s.topic_key)) is not None and t.category.value in PLACEMENT_CAT_VALUES
            ]
        return [s.model_dump(mode="json") for s in scripts]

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
        topics_by_key = {t.topic_key: t for t in db.list_topics(limit=200)}
        scripts_by_key = {s.topic_key: s for s in db.list_scripts(limit=200)}
        pubs_by_key = {p.topic_key: p for p in db.list_publications(limit=200)}
        remote_keys: set[str] | None = None
        if settings.storage_configured and settings.s3_public_base_url.strip():
            try:
                remote_keys = set(CloudStorageClient(settings)._existing_key_sizes("reels").keys())
            except Exception:
                remote_keys = None
        has_public_base = bool(settings.s3_public_base_url.strip())
        out = []
        for v in db.list_videos(limit=50):
            topic = topics_by_key.get(v.topic_key)
            script = scripts_by_key.get(v.topic_key)
            pub = pubs_by_key.get(v.topic_key)
            qa = VideoQAReport.model_validate_json(v.qa_json)
            row = v.model_dump(mode="json")
            row["title"] = script.payload.video_title if script else (topic.title if topic else v.topic_key)
            row["qa"] = qa.model_dump(mode="json")
            remote_exists = (
                f"reels/{v.topic_key}.mp4" in remote_keys
                if remote_keys is not None
                else has_public_base
            )
            row["file_exists"] = Path(v.mp4_path).exists() or remote_exists
            row["permalink"] = pub.permalink if pub else ""
            row["scheduled_for_ist"] = pub.scheduled_for_ist.isoformat() if pub and pub.scheduled_for_ist else None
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

    @app.get("/api/videos/{topic_key}/contact-sheet")
    def stream_contact_sheet(
        topic_key: str,
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
        settings: Settings = Depends(_get_settings),
    ) -> Response:
        rec = db.get_video(topic_key)
        candidates: list[Path] = []
        if rec is not None:
            try:
                qa = VideoQAReport.model_validate_json(rec.qa_json)
                if qa.contact_sheet_path:
                    candidates.append(Path(qa.contact_sheet_path))
            except Exception:
                pass
        job_dir = settings.project_root / "output" / "jobs" / topic_key
        candidates.extend([job_dir / "contact_sheet.png", job_dir / "qa_contact_sheet.png"])
        for path in candidates:
            if path.exists() and path.is_file():
                return FileResponse(path=path, media_type="image/png", filename=f"{topic_key}_contact_sheet.png")
        raise HTTPException(status_code=404, detail="QA contact sheet not found")

    @app.post("/api/videos/{topic_key}/approve")
    def api_approve(
        topic_key: str,
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        try:
            rec = approve_video(db, topic_key)
            ctrl = db.get_system_controls()
            settings.ist_publish_slots = tuple(ctrl.ist_publish_slots)
            scheduled = schedule_approved_videos(settings, db)
            pub = db.get_publication(rec.topic_key)
            slot_str = pub.scheduled_for_ist.isoformat() if pub and pub.scheduled_for_ist else None
            db.add_log(
                "publishing",
                f"Approved video {rec.topic_key}" + (f" & scheduled for {slot_str}" if scheduled else "."),
            )
            payload = rec.model_dump(mode="json")
            payload["scheduled_for_ist"] = slot_str
            return payload
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/videos/{topic_key}/reject")
    def api_reject(
        topic_key: str,
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        try:
            rec = reject_video(db, topic_key)
            if settings.storage_configured:
                try:
                    CloudStorageClient(settings).delete_reel_mp4(rec.topic_key)
                except Exception:
                    pass
            db.delete_video(rec.topic_key)
            db.add_log("publishing", f"Rejected & removed video {rec.topic_key}.")
            return rec.model_dump(mode="json")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/publications")
    def list_publications(
        _auth: None = Depends(_require_auth),
        db: Database = Depends(_get_db),
    ) -> list[dict]:
        topics_by_key = {t.topic_key: t for t in db.list_topics(limit=200)}
        scripts_by_key = {s.topic_key: s for s in db.list_scripts(limit=200)}
        out = []
        for p in db.list_publications(limit=50):
            row = p.model_dump(mode="json")
            sc = scripts_by_key.get(p.topic_key)
            tp = topics_by_key.get(p.topic_key)
            row["title"] = sc.payload.video_title if sc else (tp.title if tp else p.topic_key)
            out.append(row)
        return out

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
        try:
            summary, _ = run_discovery_pipeline(settings=settings, db=db)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Topic discovery failed: {exc}")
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
        try:
            recs = run_script_generation_batch(settings=settings, db=db, limit=limit)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Script generation failed: {exc}")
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
        existing_v = db.get_video(topic_key)
        remotion_dir = settings.project_root.parent / "remotion-studio"
        if not remotion_dir.exists() or shutil.which("npx") is None:
            token = settings.github_token.strip()
            if not token:
                raise HTTPException(
                    status_code=400,
                    detail="Cloud Dashboard is web-only (no Remotion/FFmpeg). Add GITHUB_TOKEN in Render Environment for 1-click rendering, or open GitHub Actions '24/7 Autonomous AI Media Brand Cycle'.",
                )
            if existing_v and existing_v.status in (VideoStatus.QA_FAILED, VideoStatus.REJECTED):
                db.delete_video(topic_key)
            gh_url = (
                f"https://api.github.com/repos/{settings.github_repo}"
                f"/actions/workflows/{settings.github_workflow_file}/dispatches"
            )
            try:
                resp = httpx.post(
                    gh_url,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/vnd.github+json",
                    },
                    json={
                        "ref": "main",
                        "inputs": {
                            "live_publish": "true" if ctrl.auto_publish_enabled else "false",
                            "topic_key": topic_key,
                        },
                    },
                    timeout=12.0,
                )
                if resp.status_code in (200, 201, 204):
                    db.add_log("video", f"Dispatched cloud render via GitHub Actions for {topic_key}.")
                    return {
                        "status": "dispatched_to_github_actions",
                        "topic_key": topic_key,
                        "message": "Cloud render queued on GitHub Actions! Refresh Reels & Approvals in ~3-5 minutes.",
                    }
                raise HTTPException(
                    status_code=502,
                    detail=f"GitHub Actions dispatch failed (HTTP {resp.status_code}). Check GITHUB_TOKEN permissions (Actions: Read and write).",
                )
            except HTTPException:
                raise
            except Exception as exc:
                raise HTTPException(status_code=502, detail=f"GitHub Actions dispatch error: {exc}")
        if existing_v and existing_v.status in (VideoStatus.QA_FAILED, VideoStatus.REJECTED):
            db.delete_video(topic_key)
        try:
            rec = produce_video_for_topic(settings=settings, db=db, topic=topic, script=script)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Render failed: {exc}")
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

    @app.post("/api/actions/publish-live/{topic_key}")
    def action_publish_live(
        topic_key: str,
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        ctrl = db.get_system_controls()
        if not (settings.auto_publish_enabled or ctrl.auto_publish_enabled):
            raise HTTPException(
                status_code=409,
                detail="Auto-publishing is disabled. Turn on 'Enable Auto-Publishing' first.",
            )
        video = db.get_video(topic_key)
        if video is None:
            raise HTTPException(status_code=404, detail="Video record not found.")
        if video.status == VideoStatus.READY_FOR_APPROVAL:
            try:
                video = approve_video(db, topic_key)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
        pub = db.get_publication(video.topic_key)
        video_url = ""
        if pub and pub.public_video_url.startswith("https://"):
            video_url = pub.public_video_url
        elif settings.s3_public_base_url.strip():
            video_url = f"{settings.s3_public_base_url.rstrip('/')}/reels/{video.topic_key}.mp4"
        if not video_url.startswith("https://"):
            raise HTTPException(
                status_code=400,
                detail="Missing public HTTPS video URL (configure S3_PUBLIC_BASE_URL).",
            )
        settings.auto_publish_enabled = True
        try:
            rec = publish_reel(
                settings=settings,
                db=db,
                topic_key_prefix=video.topic_key,
                public_video_url=video_url,
                live=True,
            )
            db.add_log("publishing", f"Live published {rec.topic_key}: {rec.permalink}")
            return rec.model_dump(mode="json")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/actions/collect-insights")
    def action_collect_insights(
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> dict:
        recs = collect_insights_for_published(settings, db)
        db.add_log("analytics", f"Collected {len(recs)} Insights snapshot(s) from Dashboard.")
        return {"collected": len(recs)}

    def _run_publish_due_job(settings: Settings, db: Database) -> None:
        publish_due_reels(settings, db)
        try:
            collect_insights_for_published(settings, db)
        except Exception as exc:
            db.add_log("analytics", f"Cron Insights refresh skipped: {exc}", level="WARNING")

    @app.post("/api/actions/publish-due")
    def action_publish_due(
        background_tasks: BackgroundTasks,
        _auth: None = Depends(_require_auth),
        settings: Settings = Depends(_get_settings),
        db: Database = Depends(_get_db),
    ) -> Response:
        ctrl = db.get_system_controls()
        if ctrl.paused:
            body = b'{"published":0,"skipped":"paused"}'
            return Response(content=body, media_type="application/json", headers={"Content-Length": str(len(body))})
        if not (settings.auto_publish_enabled or ctrl.auto_publish_enabled):
            body = b'{"published":0,"skipped":"auto_publish_disabled"}'
            return Response(content=body, media_type="application/json", headers={"Content-Length": str(len(body))})
        background_tasks.add_task(_run_publish_due_job, settings, db)
        body = b'{"status":"accepted"}'
        return Response(content=body, media_type="application/json", headers={"Content-Length": str(len(body))})

    return app
