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


def test_new_themes_tactile_assets_and_interactive_manifest() -> None:
    from ai_brand.models import NarrativeStructure
    from ai_brand.video.asset_collector import select_sfx_cues, select_tactile_stills_for_topic

    assert resolve_theme("d10_tactile_3d")["accent"] == "#0284C7"
    assert resolve_theme("braun_swiss_orange")["accent"] == "#FF5500"
    assert resolve_theme("neo_brutalist_zine")["fontStyle"] == "display"

    styles_dir = Path("/Users/garvitagarwal/Documents/antigravity-video_editing/Styles folder used in the video")
    sfx_map = {"transition": "jobs/t/sfx_t.wav", "impact_sub": "jobs/t/sfx_sub.wav", "tick_odometer": "jobs/t/sfx_tick.wav", "click": "jobs/t/sfx_clk.wav", "payoff": "jobs/t/sfx_pay.wav"}
    if styles_dir.exists():
        inv = discover_styles_inventory(styles_dir)
        assert len(inv["tactile_stills"]) > 0
        tactile = select_tactile_stills_for_topic(inv, "10x faster macOS desktop latency", count=2)
        assert len(tactile) == 2
        cues = select_sfx_cues(inv)
        assert "tick_odometer" in cues and "impact_sub" in cues

    cand = TopicCandidate(
        source_id="openai_news",
        source_name="OpenAI News",
        category=SourceCategory.AI_LAB,
        title="Meet Skydive",
        url="https://openai.com/index/meet-skydive/",
        published_at=datetime.now(timezone.utc),
        summary="10x faster desktop automation.",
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
        video_title="Meet Skydive",
        main_hook="AI controls desktop 10x faster.",
        narration=" ".join(["word"] * 120),
        estimated_duration_sec=45.0,
        voice_name="en-US-AndrewMultilingualNeural",
        visual_style_direction="d10_tactile_3d",
        narrative_structure=NarrativeStructure.RESULT_FIRST,
        storyboard=[
            StoryboardScene(
                scene_number=1,
                duration_sec=3.0,
                narration_segment="10x faster computer control.",
                visual_instruction="Hook metric",
                on_screen_text="10x Faster AI",
                visual_asset_type=VisualAssetType.MOTION_DIAGRAM,
                hero_metric="10x",
            ),
            StoryboardScene(
                scene_number=2,
                duration_sec=10.0,
                narration_segment="Voice and cursor clicks operate desktop apps.",
                visual_instruction="Show prompt typing",
                on_screen_text="Voice to Actions",
                visual_asset_type=VisualAssetType.SCREEN_RECORDING,
                motion_preset="cursor_click_demo",
                interaction_prompt="Clean up my project downloads",
            ),
            StoryboardScene(
                scene_number=3,
                duration_sec=10.0,
                narration_segment="Compare slow manual clicks vs instant voice actions.",
                visual_instruction="Before after cards",
                on_screen_text="Speed Boost",
                visual_asset_type=VisualAssetType.MOTION_DIAGRAM,
                motion_preset="split_comparison",
                comparison_pair=["Manual Clicks", "10x Voice Control"],
            ),
            StoryboardScene(
                scene_number=4,
                duration_sec=12.0,
                narration_segment="Runs natively with tactile hardware speed.",
                visual_instruction="Showcase tactile hardware",
                on_screen_text="Native macOS",
                visual_asset_type=VisualAssetType.AI_ILLUSTRATION,
            ),
            StoryboardScene(
                scene_number=5,
                duration_sec=10.0,
                narration_segment="Try it today.",
                visual_instruction="CTA",
                on_screen_text="Try It Now",
                visual_asset_type=VisualAssetType.B_ROLL,
            ),
        ],
        subtitle_phrases=["10x faster"],
        instagram_caption="Meet Skydive.",
        hashtags=["#AI"],
        source_references=[topic.canonical_url],
        claims_made=["Over 10x faster than prior capabilities."],
    )
    script = VideoScriptRecord(
        topic_key=topic.topic_key,
        payload=payload,
        validation=ScriptValidationResult(passed=True, word_count=120, claim_check=ClaimCheckResult(passed=True)),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    manifest = build_render_manifest(
        topic=topic,
        script=script,
        job_rel_prefix="jobs/sky",
        voiceover_duration_sec=43.0,
        captions=[],
        screenshot_rel_paths=[],
        broll_rel_paths=["jobs/sky/broll_0.mp4"],
        sfx_rel_map=sfx_map,
        tactile_rel_paths=["jobs/sky/tactile_0.jpg"],
        fps=60,
    )
    layouts = [s["layout"] for s in manifest["scenes"]]
    assert layouts == ["kinetic_hook", "interactive_prompt", "split_comparison", "tactile_3d_card", "cta_lockup"]
    assert manifest["scenes"][0]["durationFrames"] <= 204
    assert manifest["scenes"][-1]["durationFrames"] <= 204
    assert len(manifest["scenes"][1]["cardDetails"]) == 3
    assert len(manifest["sfxEvents"]) >= 4
    frames = [e["frame"] for e in manifest["sfxEvents"]]
    assert all(b - a >= 16 for a, b in zip(frames, frames[1:]))

    from ai_brand.video.style_planner import _extract_diagram_nodes
    nodes_dec = _extract_diagram_nodes("10.8% AUC Gain in recent tests", "RAD-TFM Paper")
    assert "10.8% AUC Gain" in nodes_dec
    nodes_contr = _extract_diagram_nodes("Whether it's fast or not", "Speed Test")
    assert any("It's" in n for n in nodes_contr)


def test_retention_qa_gating_contact_sheet_and_single_repair(tmp_path: Path) -> None:
    import subprocess
    from ai_brand.video.pipeline import apply_single_retention_repair
    from ai_brand.video.qa_inspector import (
        RETENTION_CATEGORIES,
        RetentionCategoryScore,
        VideoQAReport,
        build_contact_sheet,
        evaluate_retention_report,
        inspect_rendered_video,
    )

    scores = [
        RetentionCategoryScore(category=cat, score=6 if idx == 1 else 8, suggestion="Tighten opening 3s")
        for idx, cat in enumerate(RETENTION_CATEGORIES)
    ]
    ret = evaluate_retention_report(scores, threshold=7)
    assert not ret.passed
    assert ret.weak_categories == ["first_3_sec_curiosity"]
    assert "do not guarantee virality" in ret.disclaimer.lower()

    fake_mp4 = tmp_path / "synthetic_test.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=1080x1920:rate=60:duration=5",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=5:sample_rate=48000",
            "-af",
            "loudnorm=I=-15.5:TP=-2:LRA=7,afade=t=out:st=4.3:d=0.65",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(fake_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    sheet = build_contact_sheet(fake_mp4, 5.0, tmp_path / "sheet.png")
    assert sheet is not None and sheet.exists()

    payload = GeneratedScriptPayload(
        video_title="Test",
        main_hook="Hook",
        narration="word " * 40,
        estimated_duration_sec=5.0,
        voice_name="en-US-AndrewMultilingualNeural",
        visual_style_direction="clean_light_architectural_grid",
        storyboard=[],
        subtitle_phrases=[],
        instagram_caption="Cap",
        hashtags=["#AI"],
        source_references=["https://example.com"],
        claims_made=[],
    )
    srec = VideoScriptRecord(
        topic_key="t1",
        payload=payload,
        validation=ScriptValidationResult(passed=True, word_count=40, claim_check=ClaimCheckResult(passed=True)),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    qa = inspect_rendered_video(fake_mp4, srec, expected_min_duration=4.5, work_dir=tmp_path, run_vision_qa=False)
    assert qa.technical_passed, qa.technical_issues
    assert qa.audio_stream_present
    assert qa.tail_fade_verified
    assert qa.sampled_frame_count >= 4
    assert qa.black_frame_segments == 0
    assert Path(qa.contact_sheet_path).exists()

    repaired, changed = apply_single_retention_repair(
        {
            "fps": 60,
            "scenes": [
                {"durationFrames": 260, "layout": "kinetic_hook"},
                {"durationFrames": 300, "layout": "broll_card"},
                {"durationFrames": 300, "layout": "broll_card"},
                {"durationFrames": 180, "layout": "cta_lockup"},
            ],
        },
        VideoQAReport(passed=False, technical_passed=True, retention_passed=False, retention=ret),
        tactile_rel_paths=["jobs/t/tactile_0.jpg"],
    )
    assert changed
    assert repaired["scenes"][0]["durationFrames"] == 144
    assert repaired["scenes"][2]["layout"] != repaired["scenes"][1]["layout"]

    cand = TopicCandidate(
        source_id="openai_news",
        source_name="OpenAI News",
        category=SourceCategory.AI_LAB,
        title="Fast Pacing Check",
        url="https://openai.com/index/meet-skydive/",
        published_at=datetime.now(timezone.utc),
        summary="Subdivision pacing check.",
    )
    ver = verify_candidate(cand, check_remote_url=False)
    sc, fmt = score_topic(cand, ver)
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
        scores=sc,
        total_score=sc.total,
        status=TopicStatus.SELECTED,
        suggested_format=fmt,
        discovered_at=datetime.now(timezone.utc),
    )

    # Subdivide long body scenes so no scene holds longer than 5.0s (300 frames at 60fps)
    sub_manifest = build_render_manifest(
        topic=topic,
        script=VideoScriptRecord(
            topic_key=topic.topic_key,
            payload=GeneratedScriptPayload(
                video_title="Fast Pacing Check",
                main_hook="Faster workflow.",
                narration="word " * 120,
                estimated_duration_sec=45.0,
                voice_name="en-US-AndrewMultilingualNeural",
                visual_style_direction="product_demo_screen_capture",
                storyboard=[
                    StoryboardScene(
                        scene_number=1,
                        duration_sec=3.0,
                        narration_segment="Hook here.",
                        visual_instruction="Hook",
                        on_screen_text="10x Faster AI",
                        visual_asset_type=VisualAssetType.MOTION_DIAGRAM,
                    ),
                    StoryboardScene(
                        scene_number=2,
                        duration_sec=18.0,
                        narration_segment="Meet Skydive, a new interface for macOS. It turns words into actions cleanly.",
                        visual_instruction="Desktop UI",
                        on_screen_text="Meet Skydive",
                        visual_asset_type=VisualAssetType.PRODUCT_SCREENSHOT,
                    ),
                    StoryboardScene(
                        scene_number=3,
                        duration_sec=18.0,
                        narration_segment="Works over 10x faster. Streams live video and voice tokens.",
                        visual_instruction="Workflow",
                        on_screen_text="Live Video Feed",
                        visual_asset_type=VisualAssetType.MOTION_DIAGRAM,
                    ),
                    StoryboardScene(
                        scene_number=4,
                        duration_sec=6.0,
                        narration_segment="Try it today.",
                        visual_instruction="CTA",
                        on_screen_text="Try It Now",
                        visual_asset_type=VisualAssetType.B_ROLL,
                    ),
                ],
                subtitle_phrases=["Fast"],
                instagram_caption="Fast.",
                hashtags=["#AI"],
                source_references=[topic.canonical_url],
                claims_made=[],
            ),
            validation=ScriptValidationResult(passed=True, word_count=120, claim_check=ClaimCheckResult(passed=True)),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        ),
        job_rel_prefix="jobs/sub",
        voiceover_duration_sec=42.0,
        captions=[],
        screenshot_rel_paths=[],
        broll_rel_paths=["jobs/sub/b0.mp4"],
        sfx_rel_map={"transition": "jobs/sub/t.wav", "click": "jobs/sub/c.wav", "payoff": "jobs/sub/p.wav"},
        tactile_rel_paths=["jobs/sub/t0.jpg"],
        fps=60,
        max_beat_sec=4.6,
    )
    assert len(sub_manifest["scenes"]) >= 8
    assert all(s["durationFrames"] <= 300 for s in sub_manifest["scenes"])
    sub_layouts = [s["layout"] for s in sub_manifest["scenes"]]
    assert all(a != b for a, b in zip(sub_layouts, sub_layouts[1:]))
    # Mid-video layouts use zero-repeat diverse custom & interactive presets first
    mid_layouts = sub_layouts[1:-1]
    assert len(set(mid_layouts)) >= min(len(mid_layouts), 7)


def test_media_search_open_page_and_wikimedia_mocked(tmp_path: Path) -> None:
    import httpx
    from ai_brand.video.media_search import extract_open_page_images, search_wikimedia_images

    png_bytes = b"\x89PNG\r\n\x1a\n" + (b"0" * 16_000)

    def handler(request: httpx.Request) -> httpx.Response:
        u = str(request.url)
        if "example.org/post" in u:
            return httpx.Response(
                200,
                headers={"content-type": "text/html"},
                text='<html><head><meta property="og:image" content="https://example.org/hero.png"/></head></html>',
            )
        if "example.org/hero.png" in u or "upload.wikimedia.org" in u:
            return httpx.Response(200, headers={"content-type": "image/png"}, content=png_bytes)
        if "commons.wikimedia.org/w/api.php" in u:
            return httpx.Response(
                200,
                json={
                    "query": {
                        "pages": {
                            "1": {
                                "imageinfo": [
                                    {
                                        "mime": "image/png",
                                        "width": 1200,
                                        "thumburl": "https://upload.wikimedia.org/demo.png",
                                    }
                                ]
                            }
                        }
                    }
                },
            )
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    hero = extract_open_page_images("https://example.org/post", tmp_path, client=client)
    assert len(hero) == 1 and hero[0].exists()
    commons = search_wikimedia_images("Skydive desktop AI", tmp_path, client=client)
    assert len(commons) == 1 and commons[0].exists()
