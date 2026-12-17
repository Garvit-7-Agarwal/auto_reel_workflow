"""End-to-end Phase 4 video production pipeline: audio -> assets -> manifest -> render -> QA."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ai_brand.config import Settings
from ai_brand.db import Database
from ai_brand.models import VerifiedTopic, VideoBuildRecord, VideoScriptRecord, VideoStatus
from ai_brand.video.asset_collector import (
    capture_product_screenshots,
    discover_styles_inventory,
    select_brolls_for_topic,
    select_sfx_cues,
)
from ai_brand.video.audio_engine import synthesize_royalty_free_bgm, synthesize_voiceover
from ai_brand.video.qa_inspector import inspect_rendered_video
from ai_brand.video.renderer import render_with_remotion
from ai_brand.video.style_planner import build_render_manifest


def produce_video_for_topic(
    settings: Settings,
    db: Database,
    topic: VerifiedTopic,
    script: VideoScriptRecord,
    fps: int = 60,
    run_vision_qa: bool = True,
) -> VideoBuildRecord:
    """Produce, render, and QA-check a complete 9:16 Reel for one verified script."""
    workspace_root = settings.project_root.parent
    remotion_dir = workspace_root / "remotion-studio"
    styles_dir = workspace_root / "Styles folder used in the video"
    work_dir = settings.project_root / "output" / "jobs" / topic.topic_key
    work_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = settings.project_root / "output" / "reels" / f"{topic.topic_key}.mp4"

    # 1. Voiceover + exact word timings ($0 edge-tts)
    lead_in_ms = 350
    vo_mp3, vo_dur, captions = synthesize_voiceover(
        narration=script.payload.narration,
        voice_name=script.payload.voice_name or settings.tts_default_voice,
        out_mp3=work_dir / "voiceover.mp3",
        lead_in_ms=lead_in_ms,
    )

    # 2. Royalty-free ambient BGM matched to duration & mood ($0)
    outro_hold_sec = 1.6
    total_target_sec = (lead_in_ms / 1000.0) + vo_dur + outro_hold_sec
    bgm_wav = synthesize_royalty_free_bgm(
        duration_sec=total_target_sec,
        style_direction=script.payload.visual_style_direction,
        out_wav=work_dir / "bgm.wav",
    )

    # 3. Real webpage scroll-depth screenshots + surviving Styles B-rolls & SFX
    shot_paths = capture_product_screenshots(
        url=topic.canonical_url,
        out_dir=work_dir,
        remotion_dir=remotion_dir,
    )
    inventory = discover_styles_inventory(styles_dir)
    selected_brolls = select_brolls_for_topic(
        inventory,
        f"{topic.title} {script.payload.narration}",
        count=3,
    )
    sfx_cues = select_sfx_cues(inventory)

    job_rel_prefix = f"jobs/{topic.topic_key}"
    staged_files: dict[str, Path] = {
        "voiceover.mp3": vo_mp3,
        "bgm.wav": bgm_wav,
    }
    screenshot_rel_paths: list[str] = []
    for idx, spath in enumerate(shot_paths):
        rel = f"source_shot_{idx}.png"
        staged_files[rel] = spath
        screenshot_rel_paths.append(f"{job_rel_prefix}/{rel}")

    broll_rel_paths: list[str] = []
    for idx, bpath in enumerate(selected_brolls):
        rel = f"broll_{idx}.mp4"
        staged_files[rel] = bpath
        broll_rel_paths.append(f"{job_rel_prefix}/{rel}")

    sfx_rel_map: dict[str, str] = {}
    for cue_name, spath in sfx_cues.items():
        rel = f"sfx_{cue_name}.wav"
        staged_files[rel] = spath
        sfx_rel_map[cue_name] = f"{job_rel_prefix}/{rel}"

    # 4. Build multi-theme RenderManifest
    manifest = build_render_manifest(
        topic=topic,
        script=script,
        job_rel_prefix=job_rel_prefix,
        voiceover_duration_sec=vo_dur,
        captions=captions,
        screenshot_rel_paths=screenshot_rel_paths,
        broll_rel_paths=broll_rel_paths,
        sfx_rel_map=sfx_rel_map,
        fps=fps,
        lead_in_ms=lead_in_ms,
        outro_hold_sec=outro_hold_sec,
    )

    # 5. Render MP4 via Remotion
    render_with_remotion(
        remotion_dir=remotion_dir,
        topic_key=topic.topic_key,
        manifest=manifest,
        staged_files=staged_files,
        out_mp4=out_mp4,
        cleanup_public_job=True,
    )

    # 6. Automated QA (ffprobe + ebur128 + Gemini Vision frame inspection)
    qa = inspect_rendered_video(
        mp4_path=out_mp4,
        script=script,
        expected_min_duration=vo_dur,
        work_dir=work_dir,
        gemini_api_key=settings.gemini_api_key,
        vision_model=settings.gemini_verifier_model,
        run_vision_qa=run_vision_qa,
    )

    now = datetime.now(timezone.utc)
    record = VideoBuildRecord(
        topic_key=topic.topic_key,
        mp4_path=str(out_mp4),
        style_direction=script.payload.visual_style_direction,
        voice_name=script.payload.voice_name,
        duration_sec=qa.duration_sec,
        status=VideoStatus.READY_FOR_APPROVAL if qa.passed else VideoStatus.QA_FAILED,
        qa_json=qa.model_dump_json(),
        created_at=now,
        updated_at=now,
    )
    db.save_video(record)
    return record
