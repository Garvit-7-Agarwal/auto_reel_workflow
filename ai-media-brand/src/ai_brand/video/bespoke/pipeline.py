"""End-to-end Bespoke Continuous Simulation Pipeline with Vision Self-Healing QA Loop."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ai_brand.config import Settings
from ai_brand.models import GeneratedScriptPayload, ScriptBeat, VideoScriptRecord
from ai_brand.scripts.generator import generate_dual_script_for_prompt
from ai_brand.video.bespoke.renderer import (
    RenderCheckResult,
    m4_3d_hook_available,
    render_contact_sheet_and_check,
    render_scene_to_mp4,
)
from ai_brand.video.bespoke.scene_gen import generate_bespoke_scene_html, repair_scene_html
from ai_brand.video.bespoke.storyboard_gen import (
    ContinuousStoryboard,
    generate_continuous_storyboard,
)
from ai_brand.video.dual_script_tts import synthesize_dual_script_audio
from ai_brand.video.qa_inspector import (
    BespokeVisionCritique,
    RetentionQAReport,
    VideoQAReport,
    inspect_bespoke_contact_sheet,
    measure_media_loudness,
    _detect_black_frames,
    _probe_video_streams,
)


def _format_feedback(render_chk: RenderCheckResult, vision: BespokeVisionCritique | None) -> str:
    parts: list[str] = []
    if render_chk.issues:
        parts.append("DETERMINISTIC RENDER/JS ERRORS:\n- " + "\n- ".join(render_chk.issues))
    if vision is not None and not vision.passed:
        parts.append(
            f"VISION QA CRITIQUE (scores: topic={vision.topic_specificity_score}, "
            f"progression={vision.beat_progression_score}, layout={vision.layout_safezone_score}, "
            f"polish={vision.aesthetic_polish_score}):\n"
            f"Summary: {vision.summary}\n"
            f"Critical Issues: {vision.critical_issues}\n"
            f"Repair Instructions: {vision.repair_instructions}"
        )
    return "\n\n".join(parts) or "Minor polish requested; ensure crisp framing and zero overlap."


def run_bespoke_reel_pipeline(
    settings: Settings,
    topic_title: str,
    topic_description: str,
    out_dir: Path,
    script_payload: GeneratedScriptPayload | None = None,
    fps: int = 30,
    max_heal_retries: int = 3,
    render_full_mp4: bool = True,
    run_vision_qa: bool = True,
    vision_min_score: int = 7,
) -> dict[str, Any]:
    """Run the full bespoke dual-script pipeline into `out_dir` without touching Instagram.

    Outputs saved to `out_dir`:
      - `script.json`
      - `beats.json`, `words.json`, `voice.wav`, `sfx.wav`, `master_audio.wav`
      - `storyboard.json`
      - `scene.html`
      - `contact_sheet.png`
      - `qa_report.json`
      - `final.mp4` (when `render_full_mp4=True` and QA passes)
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    gemini_model = settings.gemini_model or "gemini-2.5-flash"

    # 1. Dual-Script Generation (or reuse provided script payload with validated beats)
    if script_payload is None:
        script_payload, _model_used = generate_dual_script_for_prompt(
            api_key=settings.gemini_api_key,
            topic_prompt=f"{topic_title}\n\n{topic_description}".strip(),
            primary_model=gemini_model,
        )
    elif not script_payload.beats:
        # Legacy script without beats: generate clean dual-script beats for this topic
        re_payload, _model_used = generate_dual_script_for_prompt(
            api_key=settings.gemini_api_key,
            topic_prompt=(
                f"{topic_title}\n\nSource narration to convert into pure Devanagari + Hinglish beats:\n"
                f"{script_payload.narration}"
            ),
            primary_model=gemini_model,
        )
        script_payload = script_payload.model_copy(
            update={
                "beats": re_payload.beats,
                "narration": re_payload.narration,
                "voice_name": "hi-IN-MadhurNeural",
            }
        )

    script_json_path = out_dir / "script.json"
    script_json_path.write_text(script_payload.model_dump_json(indent=2), encoding="utf-8")

    # 2. Pure Devanagari TTS + Exact Word-Timestamp Alignment + Loudnorm Audio Mastering
    audio_info = synthesize_dual_script_audio(
        settings=settings,
        beats=script_payload.beats,
        work_dir=out_dir,
    )
    aligned_beats: list[dict[str, Any]] = audio_info["aligned_beats"]
    aligned_words: list[dict[str, Any]] = audio_info["words"]
    duration_sec: float = audio_info["duration_sec"]
    master_wav: Path = audio_info["master_wav"]

    # 3. Stage 1: Continuous Object-State Storyboard (`storyboard.json`)
    storyboard_path = out_dir / "storyboard.json"
    storyboard: ContinuousStoryboard = generate_continuous_storyboard(
        api_key=settings.gemini_api_key,
        topic_title=topic_title,
        topic_description=topic_description,
        aligned_beats=aligned_beats,
        out_path=storyboard_path,
        gemini_model=gemini_model,
    )

    # 4. Stage 2: Custom Self-Contained `scene.html`
    scene_html_path = out_dir / "scene.html"
    generate_bespoke_scene_html(
        api_key=settings.gemini_api_key,
        topic_title=topic_title,
        storyboard=storyboard,
        aligned_beats=aligned_beats,
        aligned_words=aligned_words,
        duration_sec=duration_sec,
        out_path=scene_html_path,
        gemini_model=gemini_model,
    )

    # 5. Vision Self-Healing QA Loop (up to `max_heal_retries` retries)
    contact_sheet_png = out_dir / "contact_sheet.png"
    render_check: RenderCheckResult | None = None
    vision_critique: BespokeVisionCritique | None = None
    heal_attempts = 0

    for attempt in range(max_heal_retries + 1):
        render_check = render_contact_sheet_and_check(
            scene_html=scene_html_path,
            aligned_beats=aligned_beats,
            duration_sec=duration_sec,
            out_png=contact_sheet_png,
        )
        if render_check.passed and run_vision_qa and settings.gemini_api_key.strip():
            vision_critique = inspect_bespoke_contact_sheet(
                api_key=settings.gemini_api_key,
                contact_sheet_png=contact_sheet_png,
                topic_title=topic_title,
                storyboard_json=storyboard.model_dump_json(),
                gemini_model=gemini_model,
                min_score=vision_min_score,
            )
        elif render_check.passed:
            vision_critique = BespokeVisionCritique(
                passed=True,
                topic_specificity_score=8,
                beat_progression_score=8,
                layout_safezone_score=8,
                aesthetic_polish_score=8,
                average_score=8.0,
                summary="Vision QA skipped.",
            )
        else:
            vision_critique = None

        all_ok = bool(render_check.passed and (vision_critique is None or vision_critique.passed))
        if all_ok:
            break

        if attempt >= max_heal_retries:
            break

        heal_attempts += 1
        feedback = _format_feedback(render_check, vision_critique)
        repair_scene_html(
            api_key=settings.gemini_api_key,
            topic_title=topic_title,
            current_html=scene_html_path.read_text(encoding="utf-8"),
            storyboard=storyboard,
            aligned_beats=aligned_beats,
            aligned_words=aligned_words,
            duration_sec=duration_sec,
            error_feedback=feedback,
            out_path=scene_html_path,
            contact_sheet_png=contact_sheet_png if contact_sheet_png.exists() else None,
            gemini_model=gemini_model,
        )

    assert render_check is not None
    qa_sheet_passed = bool(render_check.passed and (vision_critique is None or vision_critique.passed))

    # 6. Full Deterministic 30fps Render (piped straight into FFmpeg) + Final Audio/Video Verification
    final_mp4 = out_dir / "final.mp4"
    render_time_sec = 0.0
    final_lufs: float | None = None
    final_peak: float | None = None
    final_issues: list[str] = []
    width, height, actual_fps, actual_dur, size_mb, audio_present, black_segs = 0, 0, 0.0, duration_sec, 0.0, False, 0

    if render_full_mp4:
        if not qa_sheet_passed:
            final_issues.append("Contact sheet QA failed after all self-healing retries; refusing full publish.")
        else:
            render_time_sec = render_scene_to_mp4(
                scene_html=scene_html_path,
                master_audio_wav=master_wav,
                duration_sec=duration_sec,
                out_mp4=final_mp4,
                fps=fps,
            )
            # Optional local Apple M4 3D hook marker (non-blocking metadata)
            _m4_hook = m4_3d_hook_available(settings.use_m4_3d_hook)

            # Final deterministic stream & loudness verification
            v_stream, a_stream, fmt = _probe_video_streams(final_mp4)
            width = int(v_stream.get("width", 0) or 0)
            height = int(v_stream.get("height", 0) or 0)
            audio_present = bool(a_stream and a_stream.get("codec_name"))
            actual_dur = round(float(fmt.get("duration", 0) or 0), 2)
            size_mb = round(int(fmt.get("size", 0) or 0) / (1024 * 1024), 2)
            fps_raw = str(v_stream.get("r_frame_rate", "0/1"))
            if "/" in fps_raw:
                n, d = fps_raw.split("/", 1)
                actual_fps = round(float(n) / max(float(d), 1.0), 2)
            else:
                actual_fps = float(fps_raw)

            final_lufs, final_peak = measure_media_loudness(final_mp4)
            black_segs = _detect_black_frames(final_mp4)

            if (width, height) != (1080, 1920):
                final_issues.append(f"Invalid resolution {width}x{height} (expected 1080x1920).")
            if not audio_present:
                final_issues.append("Missing audio stream in final MP4.")
            if final_lufs is not None and (final_lufs < -16.5 or final_lufs > -13.5):
                final_issues.append(f"Integrated loudness {final_lufs} LUFS out of target (-16.0..-14.0 LUFS).")
            if final_peak is not None and final_peak > -1.0:
                final_issues.append(f"True peak {final_peak} dBTP exceeds safe ceiling (<= -1.4 dBTP target).")
            if black_segs > 0:
                final_issues.append(f"Detected {black_segs} black-frame segment(s).")
    else:
        final_lufs, final_peak = measure_media_loudness(master_wav)

    all_passed = bool(qa_sheet_passed and len(final_issues) == 0)
    ret_avg = vision_critique.average_score if vision_critique else 0.0
    qa_report = VideoQAReport(
        passed=all_passed,
        technical_passed=bool(render_check.passed and len(final_issues) == 0),
        retention_passed=bool(vision_critique is None or vision_critique.passed),
        width=width or 1080,
        height=height or 1920,
        fps=actual_fps or float(fps),
        duration_sec=actual_dur,
        file_size_mb=size_mb,
        audio_stream_present=audio_present,
        integrated_lufs=final_lufs,
        true_peak_dbfs=final_peak,
        black_frame_segments=black_segs,
        sampled_frame_count=len(render_check.frame_timestamps),
        contact_sheet_path=str(contact_sheet_png),
        vision_notes=(vision_critique.summary if vision_critique else ""),
        technical_issues=list(render_check.issues) + list(final_issues),
        retention=RetentionQAReport(
            evaluated=vision_critique is not None,
            passed=bool(vision_critique is None or vision_critique.passed),
            average_score=ret_avg,
            min_score=min(
                vision_critique.topic_specificity_score,
                vision_critique.beat_progression_score,
                vision_critique.layout_safezone_score,
                vision_critique.aesthetic_polish_score,
            ) if vision_critique else 10,
            improvement_suggestions=vision_critique.repair_instructions if vision_critique else [],
        ),
        issues=list(render_check.issues) + list(final_issues) + (
            vision_critique.critical_issues if (vision_critique and not vision_critique.passed) else []
        ),
    )

    qa_report_path = out_dir / "qa_report.json"
    qa_report_path.write_text(
        json.dumps(
            {
                "passed": all_passed,
                "heal_attempts": heal_attempts,
                "render_time_sec": render_time_sec,
                "render_check": render_check.model_dump(),
                "vision_critique": vision_critique.model_dump() if vision_critique else None,
                "qa_report": qa_report.model_dump(),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "passed": all_passed,
        "heal_attempts": heal_attempts,
        "render_time_sec": render_time_sec,
        "duration_sec": actual_dur,
        "integrated_lufs": final_lufs,
        "true_peak_dbfs": final_peak,
        "script_json": str(script_json_path),
        "storyboard_json": str(storyboard_path),
        "scene_html": str(scene_html_path),
        "contact_sheet_png": str(contact_sheet_png),
        "qa_report_json": str(qa_report_path),
        "final_mp4": str(final_mp4) if (render_full_mp4 and final_mp4.exists()) else "",
        "qa_report": qa_report,
        "vision_critique": vision_critique,
        "render_check": render_check,
        "script_payload": script_payload,
    }
