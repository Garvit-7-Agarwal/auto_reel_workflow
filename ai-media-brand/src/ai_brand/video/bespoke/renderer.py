"""Deterministic Playwright headless Chromium renderer -> FFmpeg pipe + 8-frame QA contact sheet."""

from __future__ import annotations

import base64
import platform
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
from playwright.sync_api import sync_playwright
from pydantic import BaseModel, Field


class RenderCheckResult(BaseModel):
    passed: bool
    js_errors: list[str] = Field(default_factory=list)
    frame_timestamps: list[float] = Field(default_factory=list)
    blank_frames: int = 0
    inter_frame_diff_mean: float = 0.0
    frozen_detected: bool = False
    contact_sheet_path: str = ""
    issues: list[str] = Field(default_factory=list)


def _chromium_launch_args() -> list[str]:
    args = [
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-gpu-sandbox",
        "--hide-scrollbars",
    ]
    # Use Metal GPU when running locally on Apple Silicon macOS
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        args.extend(["--use-gl=angle", "--use-angle=metal"])
    return args


def _choose_8_timestamps(aligned_beats: list[dict[str, Any]], duration_sec: float) -> list[float]:
    """Select 8 distinct, evenly spaced timestamps across first beat, key beats, and final beat."""
    dur = max(duration_sec, 1.0)
    n = len(aligned_beats)
    if n >= 8:
        # Spread 8 strictly unique beat indices from 0 to n-1 inclusive
        indices = sorted({int(round(i * (n - 1) / 7.0)) for i in range(8)})
        # Fill any rare collision with unused beat indices
        cand = 1
        while len(indices) < 8 and cand < n:
            if cand not in indices:
                indices.append(cand)
            cand += 1
        indices = sorted(indices[:8])
        ts: list[float] = []
        for idx in indices:
            b = aligned_beats[idx]
            if idx == 0:
                ts.append(round(min(dur - 0.1, max(0.35, b["start_s"] + 0.45)), 2))
            elif idx == n - 1:
                ts.append(round(max(0.1, min(dur - 0.35, (b["start_s"] + b["end_s"]) * 0.5)), 2))
            else:
                ts.append(round(max(0.1, min(dur - 0.15, (b["start_s"] + b["end_s"]) * 0.52)), 2))
        return sorted(ts[:8])
    return [round(max(0.1, min(dur - 0.15, dur * (i + 0.5) / 8.0)), 2) for i in range(8)]


def _wait_for_scene_ready(page, timeout_ms: int = 12000) -> None:
    page.wait_for_function(
        "() => window.__ready === true && typeof window.renderFrame === 'function'",
        timeout=timeout_ms,
    )


def _launch_chromium(playwright_obj):
    """Launch Playwright's bundled Chromium, or cleanly fall back to system Chrome/Chromium."""
    args = _chromium_launch_args()
    try:
        return playwright_obj.chromium.launch(headless=True, args=args)
    except Exception:
        candidates = (
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/usr/bin/google-chrome",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
        )
        for path in candidates:
            if Path(path).exists():
                return playwright_obj.chromium.launch(headless=True, executable_path=path, args=args)
        raise


def render_contact_sheet_and_check(
    scene_html: Path,
    aligned_beats: list[dict[str, Any]],
    duration_sec: float,
    out_png: Path,
) -> RenderCheckResult:
    """Render an 8-frame labeled PNG contact sheet, capture JS errors, and verify motion/non-blank."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    timestamps = _choose_8_timestamps(aligned_beats, duration_sec)
    js_errors: list[str] = []
    frame_arrays: list[np.ndarray] = []
    frame_pngs_b64: list[tuple[str, float, str]] = []

    with sync_playwright() as p:
        browser = _launch_chromium(p)
        context = browser.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        page = context.new_page()
        page.on("pageerror", lambda err: js_errors.append(f"PAGEERROR: {err}"))
        page.on(
            "console",
            lambda msg: js_errors.append(f"CONSOLE.ERROR: {msg.text}") if msg.type == "error" else None,
        )

        page.goto(scene_html.resolve().as_uri(), wait_until="load", timeout=20000)
        try:
            _wait_for_scene_ready(page, timeout_ms=10000)
        except Exception as exc:
            js_errors.append(f"READY_TIMEOUT: {exc}")

        for idx, t in enumerate(timestamps):
            try:
                data_url: str = page.evaluate(
                    """(ts) => {
                        window.renderFrame(ts);
                        const c = document.getElementById('stage') || document.querySelector('canvas');
                        if (!c) throw new Error('No <canvas> element found');
                        return c.toDataURL('image/png');
                    }""",
                    t,
                )
            except Exception as exc:
                js_errors.append(f"RENDER_FRAME({t}s) ERROR: {exc}")
                continue

            # Find beat caption snippet for label
            label = f"#{idx + 1} · t={t:.2f}s"
            for b in aligned_beats:
                if b["start_s"] - 0.1 <= t <= b["end_s"] + 0.1:
                    snip = str(b.get("caption_hinglish", ""))[:28]
                    label = f"#{idx + 1} · B{b['beat_id']} ({t:.1f}s) · {snip}"
                    break
            frame_pngs_b64.append((data_url, t, label))

            # Sample downscaled RGB stats via tiny offscreen canvas for fast blank/frozen check
            arr_info = page.evaluate(
                """() => {
                    const src = document.getElementById('stage') || document.querySelector('canvas');
                    const mini = document.createElement('canvas');
                    mini.width = 54; mini.height = 96;
                    const g = mini.getContext('2d');
                    g.drawImage(src, 0, 0, 54, 96);
                    return Array.from(g.getImageData(0, 0, 54, 96).data);
                }"""
            )
            arr = np.array(arr_info, dtype=np.float32).reshape((96, 54, 4))[:, :, :3]
            frame_arrays.append(arr)

        # Assemble labeled 4x2 contact sheet PNG inside Chromium (zero Pillow dependency!)
        sheet_b64 = ""
        if frame_pngs_b64:
            sheet_b64 = page.evaluate(
                """async (items) => {
                    const cols = 4, rows = 2, tw = 360, th = 640, hdr = 42, pad = 12;
                    const W = cols * tw + (cols + 1) * pad;
                    const H = rows * (th + hdr) + (rows + 1) * pad;
                    const out = document.createElement('canvas');
                    out.width = W; out.height = H;
                    const g = out.getContext('2d');
                    g.fillStyle = '#060A0F';
                    g.fillRect(0, 0, W, H);
                    for (let i = 0; i < items.length; i++) {
                        const [url, _ts, lbl] = items[i];
                        const col = i % cols, row = Math.floor(i / cols);
                        const x = pad + col * (tw + pad);
                        const y = pad + row * (th + hdr + pad);
                        g.fillStyle = '#111B29';
                        g.fillRect(x, y, tw, hdr);
                        g.fillStyle = '#48E0B0';
                        g.font = 'bold 14px Menlo, monospace';
                        g.textBaseline = 'middle';
                        g.fillText(lbl.slice(0, 38), x + 8, y + hdr / 2);
                        const img = await new Promise((res, rej) => {
                            const im = new Image();
                            im.onload = () => res(im);
                            im.onerror = rej;
                            im.src = url;
                        });
                        g.drawImage(img, x, y + hdr, tw, th);
                        g.strokeStyle = '#1F3147';
                        g.lineWidth = 2;
                        g.strokeRect(x, y, tw, th + hdr);
                    }
                    return out.toDataURL('image/png');
                }""",
                frame_pngs_b64,
            )
        browser.close()

    if sheet_b64 and "," in sheet_b64:
        out_png.write_bytes(base64.b64decode(sheet_b64.split(",", 1)[1]))

    blank_count = sum(1 for a in frame_arrays if float(np.std(a)) < 6.0)
    diffs: list[float] = []
    for i in range(1, len(frame_arrays)):
        diffs.append(float(np.mean(np.abs(frame_arrays[i] - frame_arrays[i - 1]))))
    mean_diff = round(float(np.mean(diffs)) if diffs else 0.0, 3)
    frozen = len(frame_arrays) >= 2 and mean_diff < 1.2

    issues: list[str] = []
    if js_errors:
        issues.append(f"{len(js_errors)} JS/page error(s): " + " | ".join(js_errors[:4]))
    if len(frame_arrays) < 8:
        issues.append(f"Only rendered {len(frame_arrays)}/8 contact sheet frames.")
    if blank_count > 0:
        issues.append(f"Detected {blank_count} blank/flat frame(s) (std < 6).")
    if frozen:
        issues.append(f"Animation appears frozen across frames (mean pixel diff={mean_diff} < 1.2).")

    return RenderCheckResult(
        passed=len(issues) == 0,
        js_errors=js_errors,
        frame_timestamps=timestamps,
        blank_frames=blank_count,
        inter_frame_diff_mean=mean_diff,
        frozen_detected=frozen,
        contact_sheet_path=str(out_png) if out_png.exists() else "",
        issues=issues,
    )


def render_scene_to_mp4(
    scene_html: Path,
    master_audio_wav: Path,
    duration_sec: float,
    out_mp4: Path,
    fps: int = 30,
    jpeg_quality: int = 92,
) -> float:
    """Render deterministic `1080x1920 @ fps` frames directly piped to FFmpeg stdin + mux audio.

    Returns total wall-clock render time in seconds.
    """
    t_wall_start = time.monotonic()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    total_frames = max(1, int(round(duration_sec * fps)))

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "-",
        "-i", str(master_audio_wav),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    with sync_playwright() as p:
        browser = _launch_chromium(p)
        context = browser.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        page = context.new_page()
        page.goto(scene_html.resolve().as_uri(), wait_until="load", timeout=20000)
        _wait_for_scene_ready(page, timeout_ms=10000)

        # Render frame-by-frame deterministically and pipe JPEG bytes straight into FFmpeg
        q_float = round(max(0.75, min(0.98, jpeg_quality / 100.0)), 2)
        for frame_idx in range(total_frames):
            t = frame_idx / float(fps)
            data_url: str = page.evaluate(
                """([ts, q]) => {
                    window.renderFrame(ts);
                    const c = document.getElementById('stage') || document.querySelector('canvas');
                    return c.toDataURL('image/jpeg', q);
                }""",
                [t, q_float],
            )
            raw_jpg = base64.b64decode(data_url.split(",", 1)[1])
            proc.stdin.write(raw_jpg)

        browser.close()

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg pipe encode failed with exit code {ret}.")

    return round(time.monotonic() - t_wall_start, 2)


def m4_3d_hook_available(use_flag: bool = False) -> bool:
    """Return True only when explicitly opted in on Apple Silicon macOS with Three.js skill installed."""
    if not use_flag:
        return False
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        return False
    skill_render = Path.home() / ".gemini" / "config" / "skills" / "realistic-3d-explainers" / "engine" / "render.mjs"
    return skill_render.exists()
