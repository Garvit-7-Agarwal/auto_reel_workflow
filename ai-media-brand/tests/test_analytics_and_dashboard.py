"""Unit tests for Phase 6 Analytics & Phase 8 Control Dashboard APIs."""

from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from ai_brand.analytics.optimizer import compute_strategy_summary
from ai_brand.config import Settings
from ai_brand.dashboard.app import create_app
from ai_brand.db import Database
from ai_brand.models import (
    ClaimCheckResult,
    GeneratedScriptPayload,
    MediaInsightRecord,
    PublicationRecord,
    PublicationStatus,
    ScriptValidationResult,
    SourceCategory,
    StoryboardScene,
    TopicCandidate,
    TopicStatus,
    VerifiedTopic,
    VideoBuildRecord,
    VideoScriptRecord,
    VideoStatus,
    VisualAssetType,
)
from ai_brand.research.scorer import compute_topic_key, score_topic
from ai_brand.research.verifier import verify_candidate


def _seed_local_db(tmp_path: Path) -> tuple[Settings, Database, str]:
    db_path = tmp_path / "dash.db"
    mp4_path = tmp_path / "reel.mp4"
    mp4_path.write_bytes(b"fake-mp4-content")

    settings = Settings(
        _env_file=None,
        project_root=tmp_path,
        database_url=f"sqlite:///{db_path}",
        auto_publish_enabled=False,
        s3_public_base_url="",
    )
    db = Database(db_path)

    cand = TopicCandidate(
        source_id="google_ai_blog",
        source_name="Google AI Blog",
        category=SourceCategory.AI_LAB,
        title="Test Dashboard Topic",
        url="https://blog.google/technology/ai/test-dash/",
        published_at=datetime.now(timezone.utc),
        summary="Test",
    )
    ver = verify_candidate(cand, check_remote_url=False)
    scores, fmt = score_topic(cand, ver)
    key = compute_topic_key(ver.canonical_url)
    db.upsert_topic(
        VerifiedTopic(
            topic_key=key,
            source_id=cand.source_id,
            source_name=cand.source_name,
            category=cand.category,
            title=cand.title,
            url=cand.url,
            canonical_url=ver.canonical_url,
            published_at=cand.published_at,
            summary=cand.summary,
            verification=ver,
            scores=scores,
            total_score=scores.total,
            status=TopicStatus.SELECTED,
            suggested_format=fmt,
            discovered_at=datetime.now(timezone.utc),
        )
    )
    now = datetime.now(timezone.utc)
    payload = GeneratedScriptPayload(
        video_title="Test Reel",
        main_hook="Hook",
        narration=" ".join(["word"] * 100),
        estimated_duration_sec=50.0,
        voice_name="en-US-AndrewMultilingualNeural",
        visual_style_direction="clean_light_architectural_grid",
        storyboard=[
            StoryboardScene(
                scene_number=i,
                duration_sec=15.0,
                narration_segment="seg",
                visual_instruction="vis",
                on_screen_text="Text",
                visual_asset_type=VisualAssetType.MOTION_DIAGRAM,
            )
            for i in (1, 2, 3)
        ],
        subtitle_phrases=["Hook"],
        instagram_caption="Check out this AI update.",
        hashtags=["#AI", "#Tech"],
        source_references=[ver.canonical_url],
        claims_made=["Update launched."],
    )
    db.save_script(
        VideoScriptRecord(
            topic_key=key,
            payload=payload,
            validation=ScriptValidationResult(
                passed=True,
                word_count=100,
                claim_check=ClaimCheckResult(passed=True),
            ),
            created_at=now,
            updated_at=now,
        )
    )
    db.save_video(
        VideoBuildRecord(
            topic_key=key,
            mp4_path=str(mp4_path),
            style_direction="clean_light_architectural_grid",
            voice_name="en-US-AndrewMultilingualNeural",
            duration_sec=50.0,
            status=VideoStatus.READY_FOR_APPROVAL,
            qa_json='{"passed": true, "issues": []}',
            created_at=now,
            updated_at=now,
        )
    )
    return settings, db, key


def test_dashboard_overview_controls_scripts_and_video_streaming(tmp_path: Path) -> None:
    settings, _db, key = _seed_local_db(tmp_path)
    app = create_app(custom_settings=settings)
    client = TestClient(app)

    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "IT Placement AI" in r_home.text

    r_ov = client.get("/api/overview")
    assert r_ov.status_code == 200
    assert r_ov.json()["scripts_count"] == 1
    assert r_ov.json()["cost_summary"]["estimated_monthly_usd"] == 0.0

    r_ctrl = client.post("/api/controls", json={"paused": True, "daily_video_target": 4})
    assert r_ctrl.status_code == 200
    assert r_ctrl.json()["paused"] is True
    assert r_ctrl.json()["daily_video_target"] == 4

    r_disc = client.post("/api/actions/discover")
    assert r_disc.status_code == 409

    good_narr = " ".join(["This", "updated", "AI", "script", "explains", "things", "clearly."] * 12)
    r_edit = client.put(
        f"/api/scripts/{key}",
        json={
            "video_title": "Updated Title",
            "main_hook": "Updated Hook",
            "narration": good_narr,
            "instagram_caption": "Updated IG caption",
            "hashtags": ["AI", "#Tech"],
        },
    )
    assert r_edit.status_code == 200
    assert r_edit.json()["payload"]["video_title"] == "Updated Title"
    assert "#AI" in r_edit.json()["payload"]["hashtags"]

    r_vids = client.get("/api/videos")
    assert r_vids.status_code == 200
    assert len(r_vids.json()) == 1

    r_vid = client.get(f"/api/videos/{key}/file")
    assert r_vid.status_code == 200
    assert r_vid.content == b"fake-mp4-content"

    r_app = client.post(f"/api/videos/{key}/approve")
    assert r_app.status_code == 200
    assert r_app.json()["status"] == "approved"
    assert r_app.json()["scheduled_for_ist"] is not None

    r_strat = client.get("/api/strategy")
    assert r_strat.status_code == 200
    strat = r_strat.json()
    assert len(strat["categories"]) == 6
    assert strat["weekly_target"] == 28

    r_prio = client.post(
        "/api/strategy/priorities",
        json={"weights": {"dsa_coding": 2.4, "system_design": 1.8}},
    )
    assert r_prio.status_code == 200
    assert r_prio.json()["weights"]["dsa_coding"] == 2.4
    assert r_prio.json()["strategy"]["manual_priorities"]["system_design"] == 1.8

    r_cal = client.get("/api/calendar")
    assert r_cal.status_code == 200
    assert len(r_cal.json()) >= 1

    r_pubs = client.get("/api/publications")
    assert r_pubs.status_code == 200
    assert len(r_pubs.json()) == 1
    assert r_pubs.json()[0]["title"] == "Updated Title"

    r_live_blocked = client.post(f"/api/actions/publish-live/{key}")
    assert r_live_blocked.status_code == 409

    assert client.post(f"/api/actions/produce-video/{key}").status_code == 409
    assert client.post("/api/controls", json={"paused": False}).status_code == 200
    r_render_guard = client.post(f"/api/actions/produce-video/{key}")
    assert r_render_guard.status_code == 400
    assert "web-only" in r_render_guard.json()["detail"].lower()

    r_due = client.post("/api/actions/publish-due")
    assert r_due.status_code == 200
    assert r_due.json()["skipped"] == "auto_publish_disabled"

    # Verify GitHub Actions workflow_dispatch sends topic_key when github_token is configured
    import httpx
    from unittest.mock import patch

    sent_payloads = []
    def _fake_post(url, headers=None, json=None, timeout=12.0):
        sent_payloads.append((url, json))
        return httpx.Response(204)

    settings.github_token = "ghp_test_token"
    with patch("ai_brand.dashboard.app.httpx.post", side_effect=_fake_post):
        r_disp = client.post(f"/api/actions/produce-video/{key}")
    assert r_disp.status_code == 200
    assert r_disp.json()["status"] == "dispatched_to_github_actions"
    assert sent_payloads[0][1]["inputs"]["topic_key"] == key
    settings.github_token = ""

    r_logs = client.get("/api/logs")
    assert r_logs.status_code == 200
    assert len(r_logs.json()) >= 2


def test_dashboard_auth_and_analytics_aggregation(tmp_path: Path) -> None:
    settings, db, key = _seed_local_db(tmp_path)
    settings.dashboard_password = "secret-password"

    empty_summary = compute_strategy_summary(db)
    assert empty_summary["has_data"] is False

    now = datetime.now(timezone.utc)
    db.save_publication(
        PublicationRecord(
            topic_key=key,
            status=PublicationStatus.PUBLISHED,
            ig_media_id="ig_123",
            published_at=now,
            created_at=now,
            updated_at=now,
        )
    )
    db.save_insight(
        MediaInsightRecord(
            topic_key=key,
            ig_media_id="ig_123",
            window_label="24h",
            plays=1200,
            reach=980,
            likes=85,
            comments=9,
            shares=14,
            saved=22,
            total_interactions=130,
            collected_at=now,
        )
    )
    summary = compute_strategy_summary(db)
    assert summary["has_data"] is True
    assert summary["by_category"][0]["label"] == "ai_lab"

    client = TestClient(create_app(custom_settings=settings))
    assert client.get("/api/overview").status_code == 401
    r_ok = client.get("/api/overview", auth=("admin", "secret-password"))
    assert r_ok.status_code == 200
