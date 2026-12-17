"""Collects verified Styles assets, B-rolls, SFX, and captures live webpage screenshots."""

from __future__ import annotations

import glob
import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def find_chromium_executable(remotion_dir: Path) -> str | None:
    """Locate Remotion's bundled chrome-headless-shell or system Chromium binary."""
    patterns = [
        str(remotion_dir / "node_modules" / ".remotion" / "**" / "chrome-headless-shell"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
    ]
    for pattern in patterns:
        for match in sorted(glob.glob(pattern, recursive=True)):
            if os.path.isfile(match) and os.access(match, os.X_OK):
                return match
    return None


def _is_screenshot_informative(png_path: Path) -> bool:
    """Reject mostly blank white/loading screenshots by checking pixel variance."""
    try:
        import subprocess
        # Quick ffprobe / raw pixel check via ffmpeg histogram or PIL-free numpy if pillow absent
        from PIL import Image
        import numpy as np

        img = Image.open(png_path).convert("RGB").resize((160, 100))
        arr = np.asarray(img, dtype=np.float32)
        # Check bottom 75% (below nav header) for actual rendered content
        body = arr[25:, :, :]
        return float(np.std(body)) > 14.0
    except Exception:
        return png_path.exists() and png_path.stat().st_size > 45000


def capture_product_screenshots(
    url: str,
    out_dir: Path,
    remotion_dir: Path,
    timeout_ms: int = 16000,
) -> list[Path]:
    """Capture up to 3 scroll-depth 1280x800 screenshots of the verified source URL."""
    exe = find_chromium_executable(remotion_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    captured: list[Path] = []
    try:
        with sync_playwright() as p:
            launch_kwargs: dict = {"headless": True}
            if exe:
                launch_kwargs["executable_path"] = exe
            browser = p.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(4200)

            for idx, scroll_y in enumerate((0, 680, 1360)):
                if scroll_y > 0:
                    page.evaluate(f"window.scrollTo(0, {scroll_y})")
                    page.wait_for_timeout(600)
                shot = out_dir / f"source_shot_{idx}.png"
                page.screenshot(path=str(shot), timeout=10000)
                if shot.exists() and _is_screenshot_informative(shot):
                    captured.append(shot)
                else:
                    shot.unlink(missing_ok=True)
            browser.close()
    except Exception:
        pass
    return captured


def discover_styles_inventory(styles_dir: Path) -> dict[str, list[Path]]:
    """Scan the curated Styles folder on disk and return only files that exist."""
    if not styles_dir.exists():
        return {"brolls": [], "sfx": [], "vertical_stills": []}

    brolls = sorted((styles_dir / "B rolls").glob("*.mp4")) if (styles_dir / "B rolls").exists() else []
    sfx = sorted((styles_dir / "sound_effects").glob("*.wav")) if (styles_dir / "sound_effects").exists() else []
    stills = (
        sorted((styles_dir / "9x16_vertical").glob("*.jpg"))
        + sorted((styles_dir / "9x16_vertical").glob("*.png"))
        if (styles_dir / "9x16_vertical").exists()
        else []
    )
    return {
        "brolls": [p for p in brolls if p.is_file()],
        "sfx": [p for p in sfx if p.is_file()],
        "vertical_stills": [p for p in stills if p.is_file()],
    }


def select_brolls_for_topic(
    inventory: dict[str, list[Path]],
    topic_text: str,
    count: int = 2,
) -> list[Path]:
    """Choose topic-relevant 16:9 B-roll clips from the existing Styles folder."""
    brolls = inventory.get("brolls", [])
    if not brolls:
        return []

    lower = topic_text.lower()
    scored: list[tuple[int, Path]] = []
    for path in brolls:
        name = path.name.lower()
        score = 0
        if any(k in lower for k in ("robot", "humanoid", "hardware", "automation")) and "robot" in name:
            score += 5
        if any(k in lower for k in ("desktop", "macos", "mac", "computer", "keyboard", "cursor", "mouse", "laptop")) and any(
            k in name for k in ("keyboard", "multi_monitor", "developer")
        ):
            score += 6
        if "stressed" in name and not any(k in lower for k in ("bug", "error", "slow", "frustrat", "burnout")):
            score -= 4
        if any(k in lower for k in ("code", "developer", "open-source", "github", "api", "agent")) and any(
            k in name for k in ("code", "developer", "keyboard")
        ):
            score += 4
        if any(k in lower for k in ("music", "audio", "creative", "design", "app", "space")) and any(
            k in name for k in ("team", "developer", "smartphone")
        ):
            if "smartphone" in name and not any(m in lower for m in ("phone", "mobile", "ios", "android", "iphone")):
                score += 1
            else:
                score += 3
        if "datacenter" in name or "fiber" in name:
            score += 1
        scored.append((score, path))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [p for _, p in scored[:count]]


def select_sfx_cues(inventory: dict[str, list[Path]]) -> dict[str, Path]:
    """Pick transition, click, and payoff WAV cues that exist on disk."""
    sfx = inventory.get("sfx", [])
    mapping: dict[str, Path] = {}
    for p in sfx:
        n = p.name.lower()
        if "whoosh" in n and "transition" not in mapping:
            mapping["transition"] = p
        elif "wooden_pop" in n and "pop" not in mapping:
            mapping["pop"] = p
        elif "ceramic_keycap" in n and "click" not in mapping:
            mapping["click"] = p
        elif "minimal_bell_ping" in n and "payoff" not in mapping:
            mapping["payoff"] = p
    return mapping
