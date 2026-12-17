"""Unit tests for Phase 3 source reading, script validation, and DB persistence."""

from datetime import datetime, timezone
from pathlib import Path

from ai_brand.db import Database
from ai_brand.models import (
    ClaimCheckResult,
    GeneratedScriptPayload,
    SourceCategory,
    StoryboardScene,
    TopicCandidate,
    TopicStatus,
    VerifiedTopic,
    VideoScriptRecord,
    VisualAssetType,
)
from ai_brand.research.scorer import compute_topic_key, score_topic
from ai_brand.research.verifier import verify_candidate
from ai_brand.scripts.source_reader import extract_clean_text
from ai_brand.scripts.validator import validate_script


def _sample_payload(narration: str) -> GeneratedScriptPayload:
    return GeneratedScriptPayload(
        video_title="Mappls 3D AI World Platform",
        main_hook="India just got its own 3D AI world mapping platform.",
        narration=narration,
        estimated_duration_sec=62.0,
        voice_name="en-IN-PrabhatNeural",
        visual_style_direction="clean_light_architectural_grid",
        storyboard=[
            StoryboardScene(
                scene_number=1,
                duration_sec=15.0,
                narration_segment="Hook",
                visual_instruction="Show Mappls 3D globe",
                on_screen_text="3D AI Mappls",
                visual_asset_type=VisualAssetType.PRODUCT_SCREENSHOT,
            ),
            StoryboardScene(
                scene_number=2,
                duration_sec=25.0,
                narration_segment="Demo",
                visual_instruction="Walk through navigation UI",
                on_screen_text="Built in India",
                visual_asset_type=VisualAssetType.SCREEN_RECORDING,
            ),
            StoryboardScene(
                scene_number=3,
                duration_sec=22.0,
                narration_segment="Takeaway",
                visual_instruction="Summary CTA",
                on_screen_text="Try it free",
                visual_asset_type=VisualAssetType.MOTION_DIAGRAM,
            ),
        ],
        subtitle_phrases=["India just got", "a 3D AI map"],
        instagram_caption="MapmyIndia launched a new 3D AI world platform on Mappls.",
        hashtags=["#AI", "#IndiaAI", "#Mappls", "#TechUpdates"],
        source_references=["https://analyticsindiamag.com/example"],
        claims_made=["MapmyIndia launched a 3D AI World Platform on Mappls."],
    )


def test_extract_clean_text_strips_scripts_and_tags() -> None:
    raw = "<html><head><style>body{}</style><script>alert(1)</script></head><body><h1>Hello &amp; AI</h1><p>World</p></body></html>"
    assert extract_clean_text(raw) == "Hello & AI World"


def test_validator_catches_short_or_banned_scripts() -> None:
    short_payload = _sample_payload("Too short narration here.")
    res = validate_script(short_payload, source_text="source", run_llm_claim_check=False)
    assert not res.passed
    assert any("too short" in i.lower() for i in res.issues)

    filler_words = "Hey guys welcome back to my channel! " + ("word " * 80)
    filler_payload = _sample_payload(filler_words)
    res_filler = validate_script(filler_payload, source_text="source", run_llm_claim_check=False)
    assert not res_filler.passed
    assert any("disallowed" in i.lower() for i in res_filler.issues)


def test_validator_passes_clean_script_and_saves_to_db(tmp_path: Path) -> None:
    good_narration = " ".join(["This", "verified", "AI", "platform", "helps", "developers", "build", "faster."] * 12)
    payload = _sample_payload(good_narration)
    res = validate_script(payload, source_text="verified AI platform", run_llm_claim_check=False)
    assert res.passed

    db = Database(tmp_path / "test.db")
    cand = TopicCandidate(
        source_id="analytics_india_mag",
        source_name="Analytics India Magazine",
        category=SourceCategory.INDIA_AI,
        title="MapmyIndia 3D AI World Platform",
        url="https://analyticsindiamag.com/example",
        published_at=datetime.now(timezone.utc),
        summary="Launch announcement.",
    )
    ver = verify_candidate(cand, check_remote_url=False)
    scores, fmt = score_topic(cand, ver)
    topic = VerifiedTopic(
        topic_key=compute_topic_key(ver.canonical_url),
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
    rec = VideoScriptRecord(
        topic_key=topic.topic_key,
        payload=payload,
        validation=res,
        source_excerpt="verified AI platform",
        model_used="test-model",
        created_at=now,
        updated_at=now,
    )
    db.save_script(rec)
    loaded = db.get_script(topic.topic_key)
    assert loaded is not None
    assert loaded.payload.voice_name == "en-IN-PrabhatNeural"
    assert db.get_selected_topics_needing_scripts(limit=5) == []
