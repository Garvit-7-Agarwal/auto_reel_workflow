"""End-to-end video production pipeline: audio -> assets -> manifest -> render -> QA (+1 repair pass)."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Any

from ai_brand.config import Settings
from ai_brand.db import Database
from ai_brand.models import VerifiedTopic, VideoBuildRecord, VideoScriptRecord, VideoStatus
from ai_brand.video.autopilot_adapter import (
    build_autopilot_manifest_and_audio,
    render_autopilot_mp4,
)
from ai_brand.video.asset_collector import (
    capture_product_screenshots,
    discover_styles_inventory,
    select_brolls_for_topic,
    select_sfx_cues,
    select_tactile_stills_for_topic,
)
from ai_brand.video.audio_engine import synthesize_royalty_free_bgm, synthesize_voiceover
from ai_brand.video.bespoke.pipeline import run_bespoke_reel_pipeline
from ai_brand.video.media_search import collect_internet_topic_visuals
from ai_brand.video.qa_inspector import VideoQAReport, inspect_rendered_video
from ai_brand.video.renderer import render_with_remotion
from ai_brand.video.style_planner import build_render_manifest


def apply_single_retention_repair(
    manifest: dict[str, Any],
    qa: VideoQAReport,
    tactile_rel_paths: list[str],
) -> tuple[dict[str, Any], bool]:
    """Adjust pacing and scene variety once when QA flags weak hook or repetition."""
    scenes: list[dict[str, Any]] = manifest.get("scenes", [])
    if not scenes:
        return manifest, False

    weak = set(qa.retention.weak_categories)
    changed = False
    fps = int(manifest.get("fps", 60) or 60)

    if weak & {"first_frame_attention", "first_3_sec_curiosity", "pacing_momentum"}:
        hook_scene = scenes[0]
        target_hook_frames = int(2.4 * fps)
        if hook_scene.get("durationFrames", 180) > target_hook_frames and len(scenes) >= 3:
            delta = hook_scene["durationFrames"] - target_hook_frames
            hook_scene["durationFrames"] = target_hook_frames
            scenes[1]["durationFrames"] = scenes[1]["durationFrames"] + delta
            changed = True

    always_dedup = any(
        scenes[i].get("layout") == scenes[i - 1].get("layout")
        for i in range(1, max(1, len(scenes) - 1))
    )
    if always_dedup or weak & {"visual_non_repetition", "visual_variety", "animation_speed_balance"} or not qa.technical_passed:
        alt_layouts = ["interactive_prompt", "split_comparison", "packet_flow", "diagram_flow"]
        for idx in range(1, max(1, len(scenes) - 1)):
            cur = scenes[idx]
            prev = scenes[idx - 1]
            if cur.get("layout") == prev.get("layout") or (
                weak & {"visual_non_repetition", "visual_variety"} and cur.get("layout") == "broll_card"
            ):
                replacement = alt_layouts[idx % len(alt_layouts)]
                if tactile_rel_paths and idx % 2 == 1 and cur.get("layout") != "tactile_3d_card":
                    cur["layout"] = "tactile_3d_card"
                    cur["mediaSrc"] = tactile_rel_paths[idx % len(tactile_rel_paths)]
                else:
                    cur["layout"] = replacement
                changed = True

    if weak & {"transition_smoothness"}:
        manifest["transitionFrames"] = 18
        changed = True

    return manifest, changed


def produce_video_for_topic(
    settings: Settings,
    db: Database,
    topic: VerifiedTopic,
    script: VideoScriptRecord,
    fps: int = 60,
    run_vision_qa: bool = True,
    max_repairs: int = 1,
) -> VideoBuildRecord:
    """Produce, render, QA-check, and optionally repair once a 9:16 Reel."""
    workspace_root = settings.project_root.parent
    remotion_dir = workspace_root / "remotion-studio"
    styles_dir = workspace_root / "Styles folder used in the video"
    work_dir = settings.project_root / "output" / "jobs" / topic.topic_key
    work_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = settings.project_root / "output" / "reels" / f"{topic.topic_key}.mp4"

    # Default to the new Bespoke Continuous Simulation Engine (set REEL_ENGINE=autopilot or dynamic to fall back)
    reel_engine = os.environ.get("REEL_ENGINE", settings.reel_engine or "bespoke").strip().lower()
    if reel_engine == "bespoke":
        bespoke_res = run_bespoke_reel_pipeline(
            settings=settings,
            topic_title=topic.title,
            topic_description=topic.summary or script.payload.main_hook,
            out_dir=work_dir,
            script_payload=script.payload,
            fps=30,
            max_heal_retries=3,
            render_full_mp4=True,
            run_vision_qa=run_vision_qa,
        )
        final_mp4_str = str(bespoke_res.get("final_mp4") or "")
        if final_mp4_str and Path(final_mp4_str).exists():
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            if Path(final_mp4_str).resolve() != out_mp4.resolve():
                import shutil
                shutil.copy2(final_mp4_str, out_mp4)
        qa = bespoke_res["qa_report"]
        now = datetime.now(timezone.utc)
        record = VideoBuildRecord(
            topic_key=topic.topic_key,
            mp4_path=str(out_mp4),
            style_direction="bespoke_continuous_simulation",
            voice_name=settings.tts_en_in_voice if settings.tts_language.lower().startswith("en") else settings.tts_hindi_voice,
            duration_sec=qa.duration_sec,
            status=VideoStatus.READY_FOR_APPROVAL if qa.passed else VideoStatus.QA_FAILED,
            qa_json=qa.model_dump_json(),
            created_at=now,
            updated_at=now,
        )
        db.save_video(record)
        return record

    if reel_engine == "autopilot" and (settings.project_root / "assets" / "autopilot" / "music_bed.wav").exists():
        ep_num = max(1, len(db.list_videos(limit=500)) + 1)
        ap_manifest, voice_wav, music_bed, sfx_wav, ap_dur = build_autopilot_manifest_and_audio(
            settings=settings,
            topic=topic,
            script=script,
            work_dir=work_dir,
            episode_num=ep_num,
        )
        render_autopilot_mp4(
            remotion_dir=remotion_dir,
            manifest=ap_manifest,
            voice_wav=voice_wav,
            music_bed=music_bed,
            sfx_wav=sfx_wav,
            work_dir=work_dir,
            out_mp4=out_mp4,
        )
        qa = inspect_rendered_video(
            mp4_path=out_mp4,
            script=script,
            expected_min_duration=max(10.0, ap_dur - 2.0),
            work_dir=work_dir,
            gemini_api_key=settings.gemini_api_key,
            vision_model=settings.gemini_verifier_model,
            run_vision_qa=run_vision_qa,
        )
        now = datetime.now(timezone.utc)
        record = VideoBuildRecord(
            topic_key=topic.topic_key,
            mp4_path=str(out_mp4),
            style_direction="autopilot_obsidian_mint",
            voice_name=script.payload.voice_name or "hi-IN-MadhurNeural",
            duration_sec=qa.duration_sec,
            status=VideoStatus.READY_FOR_APPROVAL if qa.passed else VideoStatus.QA_FAILED,
            qa_json=qa.model_dump_json(),
            created_at=now,
            updated_at=now,
        )
        db.save_video(record)
        return record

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

    # 3. Genuine webpage screenshots + open-web/Wikimedia visuals + Styles stills/B-rolls & SFX
    shot_paths = capture_product_screenshots(
        url=topic.canonical_url,
        out_dir=work_dir,
        remotion_dir=remotion_dir,
    )
    if not shot_paths:
        shot_paths = collect_internet_topic_visuals(
            topic_title=topic.title,
            canonical_url=topic.canonical_url,
            out_dir=work_dir,
            timeout_seconds=8.0,
            max_assets=2,
        )
    inventory = discover_styles_inventory(styles_dir)
    mood_hint = " ".join(sc.visual_mood for sc in script.payload.storyboard)
    selected_brolls = select_brolls_for_topic(
        inventory,
        f"{topic.title} {script.payload.narration}",
        count=3,
        mood=mood_hint,
    )
    selected_tactile = select_tactile_stills_for_topic(
        inventory,
        f"{topic.title} {script.payload.visual_style_direction} {script.payload.narration}",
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

    tactile_rel_paths: list[str] = []
    for idx, tpath in enumerate(selected_tactile):
        rel = f"tactile_{idx}{tpath.suffix}"
        staged_files[rel] = tpath
        tactile_rel_paths.append(f"{job_rel_prefix}/{rel}")

    sfx_rel_map: dict[str, str] = {}
    for cue_name, spath in sfx_cues.items():
        rel = f"sfx_{cue_name}.wav"
        staged_files[rel] = spath
        sfx_rel_map[cue_name] = f"{job_rel_prefix}/{rel}"

    # 4. Build interactive RenderManifest
    manifest = build_render_manifest(
        topic=topic,
        script=script,
        job_rel_prefix=job_rel_prefix,
        voiceover_duration_sec=vo_dur,
        captions=captions,
        screenshot_rel_paths=screenshot_rel_paths,
        broll_rel_paths=broll_rel_paths,
        sfx_rel_map=sfx_rel_map,
        tactile_rel_paths=tactile_rel_paths,
        fps=fps,
        lead_in_ms=lead_in_ms,
        outro_hold_sec=outro_hold_sec,
        max_beat_sec=4.6,
    )

    # 5. Render MP4 via Remotion + Stage A/B QA (+ at most 1 automatic repair pass)
    render_with_remotion(
        remotion_dir=remotion_dir,
        topic_key=topic.topic_key,
        manifest=manifest,
        staged_files=staged_files,
        out_mp4=out_mp4,
        cleanup_public_job=True,
    )
    qa = inspect_rendered_video(
        mp4_path=out_mp4,
        script=script,
        expected_min_duration=vo_dur,
        work_dir=work_dir,
        gemini_api_key=settings.gemini_api_key,
        vision_model=settings.gemini_verifier_model,
        run_vision_qa=run_vision_qa,
    )

    if not qa.passed and max_repairs > 0:
        repaired_manifest, changed = apply_single_retention_repair(manifest, qa, tactile_rel_paths)
        if changed:
            render_with_remotion(
                remotion_dir=remotion_dir,
                topic_key=topic.topic_key,
                manifest=repaired_manifest,
                staged_files=staged_files,
                out_mp4=out_mp4,
                cleanup_public_job=True,
            )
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
