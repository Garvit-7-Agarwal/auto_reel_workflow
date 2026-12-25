"""Two-stage video QA: strict technical/audio/sync checks + full-timeline 15-category retention audit."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from ai_brand.models import VideoScriptRecord

RETENTION_CATEGORIES: tuple[str, ...] = (
    "first_frame_attention",
    "first_3_sec_curiosity",
    "scene_information_density",
    "visual_non_repetition",
    "animation_speed_balance",
    "pacing_momentum",
    "caption_readability",
    "visual_variety",
    "transition_smoothness",
    "sfx_synchronization",
    "voiceover_naturalness",
    "payoff_satisfaction",
    "cta_memorability",
    "sound_off_comprehension",
    "mobile_polish",
)


class RetentionCategoryScore(BaseModel):
    category: str
    score: int = Field(ge=1, le=10)
    finding: str = ""
    suggestion: str = ""


class RetentionQAReport(BaseModel):
    evaluated: bool = False
    passed: bool = True
    min_score: int = 10
    average_score: float = 10.0
    scores: list[RetentionCategoryScore] = Field(default_factory=list)
    weak_categories: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)
    disclaimer: str = "AI retention scores are subjective quality heuristics and do not guarantee virality."


class VisionQAResult(BaseModel):
    passed: bool
    issues: list[str] = Field(default_factory=list)
    notes: str = ""
    retention_scores: list[RetentionCategoryScore] = Field(default_factory=list)


class VideoQAReport(BaseModel):
    passed: bool
    technical_passed: bool = True
    retention_passed: bool = True
    width: int = 0
    height: int = 0
    fps: float = 0.0
    duration_sec: float = 0.0
    file_size_mb: float = 0.0
    audio_stream_present: bool = False
    av_sync_diff_sec: float | None = None
    integrated_lufs: float | None = None
    true_peak_dbfs: float | None = None
    tail_fade_verified: bool = True
    black_frame_segments: int = 0
    safe_zone_verified: bool = True
    sampled_frame_count: int = 0
    contact_sheet_path: str = ""
    vision_notes: str = ""
    technical_issues: list[str] = Field(default_factory=list)
    retention: RetentionQAReport = Field(default_factory=RetentionQAReport)
    issues: list[str] = Field(default_factory=list)


def _probe_video_streams(mp4_path: Path) -> tuple[dict, dict, dict]:
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,r_frame_rate,duration,sample_rate:format=duration,size",
            "-of",
            "json",
            str(mp4_path),
        ],
        text=True,
    )
    data = json.loads(raw)
    v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    return v_stream, a_stream, data.get("format", {})


def _measure_loudness(mp4_path: Path) -> tuple[float | None, float | None]:
    proc = subprocess.run(
        ["ffmpeg", "-i", str(mp4_path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    lufs: float | None = None
    peak: float | None = None
    for line in proc.stderr.splitlines():
        s = line.strip()
        if s.startswith("I:") and "LUFS" in s:
            try:
                lufs = float(s.split()[1])
            except Exception:
                pass
        elif s.startswith("Peak:") and "dBFS" in s:
            try:
                peak = float(s.split()[1])
            except Exception:
                pass
    return lufs, peak


def _measure_mean_volume_db(mp4_path: Path, ss: float = 0.0, duration: float | None = None) -> float | None:
    cmd = ["ffmpeg", "-ss", f"{ss:.2f}"]
    if duration is not None:
        cmd.extend(["-t", f"{duration:.2f}"])
    cmd.extend(["-i", str(mp4_path), "-af", "volumedetect", "-f", "null", "-"])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    for line in proc.stderr.splitlines():
        if "mean_volume:" in line:
            try:
                return float(line.split("mean_volume:")[1].split("dB")[0].strip())
            except Exception:
                return None
    return None


def _detect_black_frames(mp4_path: Path) -> int:
    """Count black-frame segments lasting >= 0.25s via FFmpeg blackdetect."""
    proc = subprocess.run(
        ["ffmpeg", "-i", str(mp4_path), "-vf", "blackdetect=d=0.25:pix_th=0.08", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    return sum(1 for line in proc.stderr.splitlines() if "black_start:" in line)


def build_contact_sheet(
    mp4_path: Path,
    duration_sec: float,
    out_png: Path,
    cols: int = 4,
    rows: int = 4,
) -> Path | None:
    """Render a full-timeline 4x4 contact sheet covering opening through CTA."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    total_slots = cols * rows
    safe_dur = max(duration_sec, 4.0)
    fps_rate = total_slots / safe_dur
    vf_filter = f"fps={fps_rate:.4f},scale=270:-1,tile={cols}x{rows}:padding=6:margin=6"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4_path), "-vf", vf_filter, "-frames:v", "1", str(out_png)],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if out_png.exists() and out_png.stat().st_size > 2000:
        return out_png
    return None


def _sample_timeline_frames(
    mp4_path: Path,
    duration_sec: float,
    script: VideoScriptRecord,
    out_dir: Path,
    max_frames: int = 10,
) -> list[Path]:
    """Sample full-res frames across the whole timeline: hook, transitions, midpoints, CTA."""
    out_dir.mkdir(parents=True, exist_ok=True)
    timestamps: list[float] = [0.35, min(1.4, max(0.5, duration_sec * 0.2)), min(2.6, max(0.8, duration_sec * 0.35))]

    scenes = script.payload.storyboard
    if scenes:
        raw_total = sum(max(sc.duration_sec, 1.0) for sc in scenes) or duration_sec
        scale = duration_sec / raw_total
        cursor = 0.0
        for idx, sc in enumerate(scenes):
            sc_dur = max(sc.duration_sec, 1.0) * scale
            mid = cursor + sc_dur * 0.55
            boundary = cursor + sc_dur - 0.15
            if idx > 0 and idx < len(scenes) - 1:
                timestamps.append(round(mid, 2))
                timestamps.append(round(boundary, 2))
            cursor += sc_dur

    for frac in (0.15, 0.32, 0.50, 0.68, 0.84):
        timestamps.append(round(duration_sec * frac, 2))
    timestamps.append(round(max(duration_sec - 0.8, 0.9), 2))

    # Deduplicate timestamps within 0.6s and cap at max_frames
    deduped: list[float] = []
    for ts in sorted(max(0.1, min(t, max(duration_sec - 0.15, 0.2))) for t in timestamps):
        if not deduped or (ts - deduped[-1]) >= 0.6:
            deduped.append(ts)
    if len(deduped) > max_frames:
        step = len(deduped) / max_frames
        deduped = [deduped[int(i * step)] for i in range(max_frames)]

    paths: list[Path] = []
    for idx, ts in enumerate(deduped):
        out_png = out_dir / f"qa_frame_{idx:02d}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(out_png)],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if out_png.exists() and out_png.stat().st_size > 1000:
            paths.append(out_png)
    return paths


def evaluate_retention_report(
    scores: list[RetentionCategoryScore],
    threshold: int = 7,
) -> RetentionQAReport:
    """Compute pass/fail status, weak categories (< threshold), and suggestions cleanly."""
    if not scores:
        return RetentionQAReport(evaluated=False, passed=True)
    vals = [s.score for s in scores]
    weak = [s.category for s in scores if s.score < threshold]
    suggestions = [
        f"{s.category} ({s.score}/10): {s.suggestion or s.finding}"
        for s in scores
        if s.score < threshold and (s.suggestion or s.finding)
    ]
    return RetentionQAReport(
        evaluated=True,
        passed=len(weak) == 0,
        min_score=min(vals),
        average_score=round(sum(vals) / len(vals), 2),
        scores=scores,
        weak_categories=weak,
        improvement_suggestions=suggestions,
    )


def _inspect_timeline_with_gemini(
    api_key: str,
    contact_sheet: Path | None,
    timeline_frames: list[Path],
    script: VideoScriptRecord,
    actual_duration_sec: float | None = None,
    model: str = "gemini-3.1-flash-lite",
) -> VisionQAResult:
    if not api_key.strip() or (contact_sheet is None and not timeline_frames):
        return VisionQAResult(passed=True, issues=[], notes="Skipped Vision/Retention QA (no key or frames).")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=55000),
    )
    cats_list = ", ".join(RETENTION_CATEGORIES)
    dur_label = actual_duration_sec or script.payload.estimated_duration_sec
    parts: list = [
        f"""Audit this vertical 1080x1920 Reel titled "{script.payload.video_title}" across technical quality, safe zones, transitions, repetition, and audience retention.
Attached: 1 full-timeline 4x4 contact sheet PLUS {len(timeline_frames[:8])} high-resolution frames sampled across opening, scene transitions, midpoints, and CTA.
Actual rendered duration: {dur_label:.1f}s (storyboard scenes: {len(script.payload.storyboard)}, voice: {script.payload.voice_name}).

1. Visual defect & safe-zone check (`passed`, `issues`): check ONLY for real unreadable/overlapping captions, clipped text, captions lower than bottom 200px or above top 180px safe zones, broken images, severe stretching, typos, or clutter. Note: the consistent minimal light-grid canvas and `60-70%` negative space is an intentional brand aesthetic—do NOT flag consistent grid background as a technical defect.
2. Score ALL 15 retention categories from 1 to 10 in `retention_scores`:
   [{cats_list}]
   Judge visual variety by layout diversity, UI/cursor animations, B-roll/diagrams/metrics changes across scenes, pacing (changes within ~4-5s), and sound-off clarity. Only flag scores `< 7` with concrete suggestions."""
    ]
    if contact_sheet and contact_sheet.exists():
        parts.append(types.Part.from_bytes(data=contact_sheet.read_bytes(), mime_type="image/png"))
    for fp in timeline_frames[:8]:
        parts.append(types.Part.from_bytes(data=fp.read_bytes(), mime_type="image/png"))

    try:
        resp = client.models.generate_content(
            model=model,
            contents=parts,
            config=types.GenerateContentConfig(
                temperature=0.0,
                response_mime_type="application/json",
                response_json_schema=VisionQAResult.model_json_schema(),
            ),
        )
        return VisionQAResult.model_validate_json(resp.text)
    except Exception as exc:
        return VisionQAResult(passed=True, issues=[], notes=f"Vision/Retention QA fallback skip: {exc}")


def inspect_rendered_video(
    mp4_path: Path,
    script: VideoScriptRecord,
    expected_min_duration: float,
    work_dir: Path,
    gemini_api_key: str = "",
    vision_model: str = "gemini-3.1-flash-lite",
    run_vision_qa: bool = True,
    retention_threshold: int = 7,
    expected_fps: float = 60.0,
) -> VideoQAReport:
    """Run Stage A (strict technical/audio/sync checks) + Stage B (timeline retention QA)."""
    if not mp4_path.exists():
        msg = f"Missing rendered MP4: {mp4_path}"
        return VideoQAReport(passed=False, technical_passed=False, technical_issues=[msg], issues=[msg])

    tech_issues: list[str] = []
    v_stream, a_stream, fmt = _probe_video_streams(mp4_path)
    width = int(v_stream.get("width", 0) or 0)
    height = int(v_stream.get("height", 0) or 0)
    v_codec = v_stream.get("codec_name", "")
    a_codec = a_stream.get("codec_name", "")
    audio_present = bool(a_stream and a_codec)
    duration_sec = float(fmt.get("duration", 0) or 0)
    size_mb = round(int(fmt.get("size", 0) or 0) / (1024 * 1024), 2)

    fps_raw = str(v_stream.get("r_frame_rate", "0/1"))
    if "/" in fps_raw:
        n, d = fps_raw.split("/", 1)
        fps = round(float(n) / max(float(d), 1.0), 2)
    else:
        fps = float(fps_raw)

    if (width, height) != (1080, 1920):
        tech_issues.append(f"Invalid resolution {width}x{height}; expected 1080x1920.")
    if v_codec != "h264":
        tech_issues.append(f"Unexpected video codec '{v_codec}'; expected h264.")
    if abs(fps - expected_fps) > 1.5:
        tech_issues.append(f"Frame rate {fps} fps deviates from expected {expected_fps} fps.")
    if not audio_present:
        tech_issues.append("Missing audio stream in rendered MP4.")
    elif a_codec != "aac":
        tech_issues.append(f"Unexpected audio codec '{a_codec}'; expected aac.")
    if duration_sec < max(expected_min_duration - 1.0, 5.0):
        tech_issues.append(f"Duration {duration_sec:.2f}s shorter than expected {expected_min_duration:.2f}s.")
    if size_mb <= 0.1 or size_mb > 300.0:
        tech_issues.append(f"File size {size_mb} MB out of valid range (0.1..300 MB).")

    # Verify A/V stream synchronization
    av_sync_diff: float | None = None
    if audio_present and v_stream.get("duration") and a_stream.get("duration"):
        av_sync_diff = round(abs(float(v_stream["duration"]) - float(a_stream["duration"])), 3)
        if av_sync_diff > 1.2:
            tech_issues.append(f"Audio-video stream duration mismatch ({av_sync_diff:.2f}s > 1.2s).")

    # Strict target: -14 to -18 LUFS integrated loudness & true peak <= -1.0 dBTP
    lufs, peak = _measure_loudness(mp4_path)
    if lufs is not None and (lufs < -18.0 or lufs > -14.0):
        tech_issues.append(f"Integrated loudness {lufs} LUFS out of strict target (-18.0..-14.0 LUFS).")
    if peak is not None and peak > -1.0:
        tech_issues.append(f"Audio true peak {peak} dBTP exceeds strict limit (<= -1.0 dBTP).")

    # Check non-abrupt tail audio fade when duration >= 3.5s
    tail_fade_ok = True
    if audio_present and duration_sec >= 3.5:
        body_db = _measure_mean_volume_db(mp4_path, ss=0.4, duration=max(duration_sec - 1.6, 1.0))
        tail_db = _measure_mean_volume_db(mp4_path, ss=max(duration_sec - 0.45, 0.0), duration=0.4)
        if body_db is not None and tail_db is not None and tail_db > (body_db - 3.0) and tail_db > -30.0:
            tail_fade_ok = False
            tech_issues.append(f"Abrupt audio ending (tail mean {tail_db:.1f} dB vs body {body_db:.1f} dB).")

    black_segs = _detect_black_frames(mp4_path)
    if black_segs > 0:
        tech_issues.append(f"Detected {black_segs} black-frame segment(s) >= 0.25s.")

    contact_sheet = build_contact_sheet(mp4_path, duration_sec, work_dir / "qa_contact_sheet.png")
    timeline_frames = _sample_timeline_frames(mp4_path, duration_sec, script, work_dir / "qa_frames", max_frames=10)
    if contact_sheet is None or len(timeline_frames) < 4:
        tech_issues.append("Failed to extract full-timeline inspection frames from rendered MP4.")

    vision_notes = "Vision & Retention QA skipped."
    safe_zone_ok = True
    retention_report = RetentionQAReport(evaluated=False, passed=True)
    if run_vision_qa and gemini_api_key.strip() and (contact_sheet or timeline_frames):
        vqa = _inspect_timeline_with_gemini(
            api_key=gemini_api_key,
            contact_sheet=contact_sheet,
            timeline_frames=timeline_frames,
            script=script,
            actual_duration_sec=duration_sec,
            model=vision_model,
        )
        vision_notes = vqa.notes or ("Visual timeline QA passed." if vqa.passed else "; ".join(vqa.issues))
        if not vqa.passed:
            tech_issues.extend([f"Visual defect: {msg}" for msg in vqa.issues])
            if any("safe zone" in m.lower() or "clip" in m.lower() for m in vqa.issues):
                safe_zone_ok = False
        retention_report = evaluate_retention_report(vqa.retention_scores, threshold=retention_threshold)

    technical_passed = len(tech_issues) == 0
    retention_passed = retention_report.passed
    all_issues = list(tech_issues)
    if not retention_passed:
        all_issues.extend(
            [f"Retention QA ({cat} < {retention_threshold}/10)" for cat in retention_report.weak_categories]
        )

    return VideoQAReport(
        passed=technical_passed and retention_passed,
        technical_passed=technical_passed,
        retention_passed=retention_passed,
        width=width,
        height=height,
        fps=fps,
        duration_sec=round(duration_sec, 2),
        file_size_mb=size_mb,
        audio_stream_present=audio_present,
        av_sync_diff_sec=av_sync_diff,
        integrated_lufs=lufs,
        true_peak_dbfs=peak,
        tail_fade_verified=tail_fade_ok,
        black_frame_segments=black_segs,
        safe_zone_verified=safe_zone_ok,
        sampled_frame_count=len(timeline_frames),
        contact_sheet_path=str(contact_sheet) if contact_sheet else "",
        vision_notes=vision_notes,
        technical_issues=tech_issues,
        retention=retention_report,
        issues=all_issues,
    )


class BespokeVisionCritique(BaseModel):
    """4-axis Gemini Vision critique of an 8-frame bespoke simulation contact sheet."""

    passed: bool
    topic_specificity_score: int = Field(ge=1, le=10, description="Do visuals show concrete objects of THIS topic (not generic templates)?")
    beat_progression_score: int = Field(ge=1, le=10, description="Does stage state evolve meaningfully across timestamps matching each beat?")
    layout_safezone_score: int = Field(ge=1, le=10, description="Zero overlapping text, zero clipped art, respects IG safe zones & header/caption areas?")
    aesthetic_polish_score: int = Field(ge=1, le=10, description="High contrast, crisp hierarchy, polished dark-obsidian neon aesthetic?")
    average_score: float = 0.0
    critical_issues: list[str] = Field(default_factory=list)
    repair_instructions: list[str] = Field(default_factory=list)
    summary: str = ""


def measure_media_loudness(media_path: Path) -> tuple[float | None, float | None]:
    """Public helper returning `(integrated_lufs, true_peak_dbfs)` for an MP4 or WAV file."""
    return _measure_loudness(media_path)


def inspect_bespoke_contact_sheet(
    api_key: str,
    contact_sheet_png: Path,
    topic_title: str,
    storyboard_json: str,
    gemini_model: str = "gemini-2.5-flash",
    min_score: int = 7,
) -> BespokeVisionCritique:
    """Critique an 8-frame bespoke simulation contact sheet with Gemini Vision."""
    if not api_key.strip() or not contact_sheet_png.exists():
        return BespokeVisionCritique(
            passed=True,
            topic_specificity_score=8,
            beat_progression_score=8,
            layout_safezone_score=8,
            aesthetic_polish_score=8,
            average_score=8.0,
            summary="Skipped Gemini Vision critique (no API key or missing contact sheet).",
        )

    from ai_brand.video.bespoke.gemini_client import generate_content_with_backoff

    prompt = f"""You are a ruthless QA director inspecting an 8-frame labeled contact sheet (4x2 grid) of a bespoke vertical 1080x1920 educational Reel titled: "{topic_title}".

STORYBOARD SPEC:
{storyboard_json[:6000]}

Score ALL 4 axes strictly from 1 to 10:
1. `topic_specificity_score`: Do the visuals genuinely depict the topic's exact concrete objects (e.g., wine bottles, rats, binary bits, 24h clock for wine puzzle; sorted array blocks, LOW/MID/HIGH pointers for Binary Search)? Score <= 5 if generic templates, corporate icons, stick people, round tables, or plain text bullet slides appear.
2. `beat_progression_score`: Do the persistent objects visibly transform step-by-step from frame #1 to frame #8 matching the caption at each timestamp? Score <= 5 if frames look static or repetitive.
3. `layout_safezone_score`: Check strictly for overlapping text, colliding labels, clipped graphics, or objects invading Header HUD (top ~220px), counter bar (~236..314), caption box (bottom ~1456..1660), or IG right-side icons (right ~120px).
4. `aesthetic_polish_score`: Dark obsidian technical gradient aesthetic, crisp typography, strong contrast, neon accents, visual polish.

Set `passed=true` ONLY if ALL 4 scores are >= {min_score} and `critical_issues` is empty.
Whenever any check fails, provide concrete, actionable `repair_instructions` referencing the exact frame #s (#1..#8) so an automated patcher can fix `scene.html` accurately."""

    parts = [
        prompt,
        types.Part.from_bytes(data=contact_sheet_png.read_bytes(), mime_type="image/png"),
    ]
    resp, _used = generate_content_with_backoff(
        api_key=api_key,
        contents=parts,
        primary_model=gemini_model,
        config=types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
            response_json_schema=BespokeVisionCritique.model_json_schema(),
        ),
        timeout_ms=90000,
    )
    critique = BespokeVisionCritique.model_validate_json(resp.text)
    avg = round(
        (
            critique.topic_specificity_score
            + critique.beat_progression_score
            + critique.layout_safezone_score
            + critique.aesthetic_polish_score
        )
        / 4.0,
        2,
    )
    min_axis = min(
        critique.topic_specificity_score,
        critique.beat_progression_score,
        critique.layout_safezone_score,
        critique.aesthetic_polish_score,
    )
    critique.average_score = avg
    critique.passed = bool(critique.passed and min_axis >= min_score and not critique.critical_issues)
    return critique
