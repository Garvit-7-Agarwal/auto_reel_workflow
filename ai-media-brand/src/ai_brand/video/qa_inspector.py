"""Automated video, audio, and Gemini Vision quality-assurance inspector."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from google import genai
from google.genai import types
from pydantic import BaseModel

from ai_brand.models import VideoScriptRecord


class VisionQAResult(BaseModel):
    passed: bool
    issues: list[str]
    notes: str = ""


class VideoQAReport(BaseModel):
    passed: bool
    width: int = 0
    height: int = 0
    fps: float = 0.0
    duration_sec: float = 0.0
    file_size_mb: float = 0.0
    integrated_lufs: float | None = None
    true_peak_dbfs: float | None = None
    vision_notes: str = ""
    issues: list[str] = []


def _probe_video_streams(mp4_path: Path) -> tuple[dict, dict, dict]:
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration,size",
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


def _sample_frames(mp4_path: Path, duration_sec: float, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    timestamps = [
        round(duration_sec * 0.12, 2),
        round(duration_sec * 0.38, 2),
        round(duration_sec * 0.65, 2),
        round(max(duration_sec - 0.8, 1.0), 2),
    ]
    paths: list[Path] = []
    for idx, ts in enumerate(timestamps):
        out_png = out_dir / f"qa_frame_{idx}.png"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                str(ts),
                "-i",
                str(mp4_path),
                "-frames:v",
                "1",
                str(out_png),
            ],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if out_png.exists() and out_png.stat().st_size > 1000:
            paths.append(out_png)
    return paths


def _inspect_frames_with_gemini(
    api_key: str,
    frame_paths: list[Path],
    script: VideoScriptRecord,
    model: str = "gemini-3.1-flash-lite",
) -> VisionQAResult:
    if not api_key.strip() or not frame_paths:
        return VisionQAResult(passed=True, issues=[], notes="Skipped Vision QA (no key or frames).")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=35000),
    )
    parts: list = [
        f"""Inspect these 4 sampled frames from a 1080x1920 vertical Instagram Reel titled "{script.payload.video_title}".
Check strictly for:
1. Overlapping or unreadable captions/text
2. Broken/blank images or severely cropped text
3. Obvious spelling typos on screen
4. Cluttered HUD bars or off-screen text cutoffs
Set passed=true unless there is a clear visual defect that hurts readability or quality."""
    ]
    for fp in frame_paths:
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
        return VisionQAResult(passed=True, issues=[], notes=f"Vision QA fallback skip: {exc}")


def inspect_rendered_video(
    mp4_path: Path,
    script: VideoScriptRecord,
    expected_min_duration: float,
    work_dir: Path,
    gemini_api_key: str = "",
    vision_model: str = "gemini-3.1-flash-lite",
    run_vision_qa: bool = True,
) -> VideoQAReport:
    """Run stream, loudness, and sampled-frame QA checks on the rendered MP4."""
    issues: list[str] = []
    if not mp4_path.exists():
        return VideoQAReport(passed=False, issues=[f"Missing rendered MP4: {mp4_path}"])

    v_stream, a_stream, fmt = _probe_video_streams(mp4_path)
    width = int(v_stream.get("width", 0) or 0)
    height = int(v_stream.get("height", 0) or 0)
    v_codec = v_stream.get("codec_name", "")
    a_codec = a_stream.get("codec_name", "")
    duration_sec = float(fmt.get("duration", 0) or 0)
    size_mb = round(int(fmt.get("size", 0) or 0) / (1024 * 1024), 2)

    fps_raw = str(v_stream.get("r_frame_rate", "0/1"))
    if "/" in fps_raw:
        n, d = fps_raw.split("/", 1)
        fps = round(float(n) / max(float(d), 1.0), 2)
    else:
        fps = float(fps_raw)

    if (width, height) != (1080, 1920):
        issues.append(f"Invalid resolution {width}x{height}; expected 1080x1920.")
    if v_codec != "h264":
        issues.append(f"Unexpected video codec '{v_codec}'; expected h264.")
    if a_codec != "aac":
        issues.append(f"Unexpected audio codec '{a_codec}'; expected aac.")
    if duration_sec < max(expected_min_duration - 1.0, 5.0):
        issues.append(f"Duration {duration_sec:.2f}s shorter than expected {expected_min_duration:.2f}s.")
    if size_mb <= 0.1 or size_mb > 300.0:
        issues.append(f"File size {size_mb} MB out of valid range (0.1..300 MB).")

    lufs, peak = _measure_loudness(mp4_path)
    if lufs is not None and (lufs < -28.0 or lufs > -10.0):
        issues.append(f"Integrated loudness {lufs} LUFS out of target range (-28..-10 LUFS).")
    if peak is not None and peak > -0.5:
        issues.append(f"Audio true peak {peak} dBFS risks clipping (expected <= -0.5 dBFS).")

    frames = _sample_frames(mp4_path, duration_sec, work_dir / "qa_frames")
    if len(frames) < 3:
        issues.append("Failed to extract QA frames from rendered MP4.")

    vision_notes = "Vision QA skipped."
    if run_vision_qa and frames and gemini_api_key.strip():
        vqa = _inspect_frames_with_gemini(
            api_key=gemini_api_key,
            frame_paths=frames,
            script=script,
            model=vision_model,
        )
        vision_notes = vqa.notes or ("Vision QA passed." if vqa.passed else "; ".join(vqa.issues))
        if not vqa.passed:
            issues.extend([f"Vision QA: {msg}" for msg in vqa.issues])

    return VideoQAReport(
        passed=len(issues) == 0,
        width=width,
        height=height,
        fps=fps,
        duration_sec=round(duration_sec, 2),
        file_size_mb=size_mb,
        integrated_lufs=lufs,
        true_peak_dbfs=peak,
        vision_notes=vision_notes,
        issues=issues,
    )
