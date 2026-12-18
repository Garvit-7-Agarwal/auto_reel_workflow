"""Unit tests for Phase 5 IST scheduler, approval gates, duplicate protection, and Meta Graph API."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from ai_brand.config import Settings
from ai_brand.db import Database
from ai_brand.models import (
    ClaimCheckResult,
    GeneratedScriptPayload,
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
from ai_brand.publishing.meta_client import MetaGraphClient
from ai_brand.publishing.pipeline import (
    approve_video,
    publish_reel,
    schedule_approved_videos,
)
from ai_brand.publishing.scheduler import IST, compute_next_ist_slots
from ai_brand.research.scorer import compute_topic_key, score_topic
from ai_brand.research.verifier import verify_candidate


def _seed_db(tmp_path: Path, age_days: int = 0) -> tuple[Settings, Database, str]:
    db_path = tmp_path / "pub.db"
    mp4_path = tmp_path / "reel.mp4"
    mp4_path.write_bytes(b"fake-mp4-content")

    settings = Settings(
        _env_file=None,
        project_root=tmp_path,
        database_url=f"sqlite:///{db_path}",
        auto_publish_enabled=False,
    )
    db = Database(db_path)

    cand = TopicCandidate(
        source_id="google_ai_blog",
        source_name="Google AI Blog",
        category=SourceCategory.AI_LAB,
        title="Test Publishable AI Update",
        url="https://blog.google/technology/ai/test-pub/",
        published_at=datetime.now(timezone.utc) - timedelta(days=age_days),
        summary="Test",
    )
    ver = verify_candidate(cand, max_age_days=60, check_remote_url=False)
    scores, fmt = score_topic(cand, ver)
    key = compute_topic_key(ver.canonical_url)
    topic = VerifiedTopic(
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
    db.upsert_topic(topic)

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
        source_references=[topic.canonical_url],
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


def test_ist_scheduler_assigns_non_overlapping_future_slots() -> None:
    ref = datetime(2026, 12, 17, 10, 0, tzinfo=IST)
    slots = compute_next_ist_slots(count=5, now_ist=ref)
    assert len(slots) == 5
    assert all(s > ref for s in slots)
    assert len({s.isoformat() for s in slots}) == 5


def test_approval_schedule_and_dry_run_mode(tmp_path: Path) -> None:
    settings, db, key = _seed_db(tmp_path)
    # Cannot publish before approval
    with pytest.raises(ValueError, match="Approve it first"):
        publish_reel(settings, db, key, live=False)

    approve_video(db, key)
    scheduled = schedule_approved_videos(settings, db)
    assert len(scheduled) == 1
    assert scheduled[0].status == PublicationStatus.SCHEDULED

    pub = publish_reel(settings, db, key, live=False)
    assert pub.status == PublicationStatus.DRY_RUN_PASSED


def test_live_mocked_3_step_publish_and_duplicate_block(tmp_path: Path) -> None:
    settings, db, key = _seed_db(tmp_path)
    settings.auto_publish_enabled = True
    approve_video(db, key)

    poll_count = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if request.method == "POST" and "/media_publish" in url:
            return httpx.Response(200, json={"id": "ig_media_999"})
        if request.method == "POST" and "/media" in url:
            return httpx.Response(200, json={"id": "container_123"})
        if request.method == "GET" and "/container_123" in url:
            poll_count["n"] += 1
            status = "IN_PROGRESS" if poll_count["n"] == 1 else "FINISHED"
            return httpx.Response(200, json={"status_code": status})
        if request.method == "GET" and "/ig_media_999" in url:
            return httpx.Response(
                200,
                json={"id": "ig_media_999", "permalink": "https://www.instagram.com/reel/TEST/"},
            )
        return httpx.Response(404, json={"error": {"message": "Not found"}})

    mock_http = httpx.Client(transport=httpx.MockTransport(handler))
    meta_client = MetaGraphClient(
        access_token="dummy_token",
        ig_user_id="178414000",
        client=mock_http,
    )
    # Monkeypatch wait_for_container_ready sleep interval via direct client method speed
    orig_wait = meta_client.wait_for_container_ready
    meta_client.wait_for_container_ready = lambda cid: orig_wait(cid, max_polls=3, poll_interval_sec=0.0)

    pub = publish_reel(
        settings=settings,
        db=db,
        topic_key_prefix=key,
        public_video_url="https://example.com/reel.mp4",
        live=True,
        meta_client=meta_client,
    )
    assert pub.status == PublicationStatus.PUBLISHED
    assert pub.ig_media_id == "ig_media_999"
    assert pub.permalink == "https://www.instagram.com/reel/TEST/"

    # Second attempt must block duplicate publishing
    with pytest.raises(ValueError, match="Duplicate blocked"):
        publish_reel(
            settings=settings,
            db=db,
            topic_key_prefix=key,
            public_video_url="https://example.com/reel.mp4",
            live=True,
            meta_client=meta_client,
        )


def test_stale_news_is_blocked_before_publishing(tmp_path: Path) -> None:
    settings, db, key = _seed_db(tmp_path, age_days=25)
    approve_video(db, key)
    with pytest.raises(ValueError, match="outdated news"):
        publish_reel(settings, db, key, live=False)
