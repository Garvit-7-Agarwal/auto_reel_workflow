"""Unit tests for Phase 4 style planner, asset discovery, and video DB persistence."""

from datetime import datetime, timezone
from pathlib import Path

from ai_brand.db import Database
from ai_brand.models import (
    ClaimCheckResult,
    GeneratedScriptPayload,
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
from ai_brand.video.asset_collector import discover_styles_inventory, select_brolls_for_topic
from ai_brand.video.style_planner import build_render_manifest, resolve_theme


def test_resolve_theme_selects_distinct_palettes() -> None:
    dark = resolve_theme("dark_ide_code_walkthrough")
    light = resolve_theme("clean_light_architectural_grid")
    editorial = resolve_theme("editorial_diagram_storytelling")
    assert dark["mode"] == "dark"
    assert light["mode"] == "light"
    assert dark["accent"] != light["accent"]
    assert editorial["bg"] != light["bg"]


def test_build_render_manifest_aligns_frames_and_layouts() -> None:
    cand = TopicCandidate(
        source_id="google_ai_blog",
        source_name="Google AI Blog",
        category=SourceCategory.AI_LAB,
        title="Creative Agent in Google Flow",
        url="https://blog.google/technology/ai/flow-agent/",
        published_at=datetime.now(timezone.utc),
        summary="New agent features.",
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
    payload = GeneratedScriptPayload(
        video_title="Google Flow Creative Agent",
        main_hook="Google Flow just got smarter.",
        narration=" ".join(["word"] * 120),
        estimated_duration_sec=50.0,
        voice_name="en-US-AndrewMultilingualNeural",
        visual_style_direction="editorial_diagram_storytelling",
        storyboard=[
            StoryboardScene(
                scene_number=1,
                duration_sec=10.0,
                narration_segment="Hook",
                visual_instruction="Hook line",
                on_screen_text="Google Flow Agent",
                visual_asset_type=VisualAssetType.MOTION_DIAGRAM,
            ),
            StoryboardScene(
                scene_number=2,
                duration_sec=25.0,
                narration_segment="Demo",
                visual_instruction="Show UI",
                on_screen_text="Smart Workflows",
                visual_asset_type=VisualAssetType.SCREEN_RECORDING,
            ),
            StoryboardScene(
                scene_number=3,
                duration_sec=15.0,
                narration_segment="CTA",
                visual_instruction="Follow CTA",
                on_screen_text="Try It Today",
                visual_asset_type=VisualAssetType.B_ROLL,
            ),
        ],
        subtitle_phrases=["Google Flow"],
        instagram_caption="Caption",
        hashtags=["#AI"],
        source_references=[topic.canonical_url],
        claims_made=["Google Flow added agent features."],
    )
    script = VideoScriptRecord(
        topic_key=topic.topic_key,
        payload=payload,
        validation=ScriptValidationResult(
            passed=True,
            word_count=120,
            claim_check=ClaimCheckResult(passed=True),
        ),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    manifest = build_render_manifest(
        topic=topic,
        script=script,
        job_rel_prefix="jobs/abc",
        voiceover_duration_sec=48.0,
        captions=[],
        screenshot_rel_paths=["jobs/abc/source_shot_0.png"],
        broll_rel_paths=["jobs/abc/broll_0.mp4"],
        sfx_rel_map={"transition": "jobs/abc/sfx_t.wav"},
        fps=60,
    )
    assert manifest["width"] == 1080
    assert manifest["height"] == 1920
    assert manifest["scenes"][0]["layout"] == "kinetic_hook"
    assert manifest["scenes"][1]["layout"] == "product_frame"
    assert manifest["scenes"][2]["layout"] == "cta_lockup"


def test_styles_inventory_and_video_db_roundtrip(tmp_path: Path) -> None:
    styles_dir = Path("/Users/garvitagarwal/Documents/antigravity-video_editing/Styles folder used in the video")
    if styles_dir.exists():
        inv = discover_styles_inventory(styles_dir)
        assert len(inv["brolls"]) > 0
        picks = select_brolls_for_topic(inv, "AI developer code agent", count=2)
        assert len(picks) == 2

    db = Database(tmp_path / "vid.db")
    cand = TopicCandidate(
        source_id="google_ai_blog",
        source_name="Google AI Blog",
        category=SourceCategory.AI_LAB,
        title="Test Video DB",
        url="https://blog.google/technology/ai/test-vid/",
        published_at=datetime.now(timezone.utc),
        summary="Test",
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
    vrec = VideoBuildRecord(
        topic_key=topic.topic_key,
        mp4_path="/tmp/out.mp4",
        style_direction="clean_light_architectural_grid",
        voice_name="en-US-AndrewMultilingualNeural",
        duration_sec=52.0,
        status=VideoStatus.READY_FOR_APPROVAL,
        qa_json='{"passed": true}',
        created_at=now,
        updated_at=now,
    )
    db.save_video(vrec)
    loaded = db.get_video(topic.topic_key)
    assert loaded is not None
    assert loaded.status == VideoStatus.READY_FOR_APPROVAL
