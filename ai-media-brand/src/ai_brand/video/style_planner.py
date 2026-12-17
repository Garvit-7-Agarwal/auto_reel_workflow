"""Builds topic-specific multi-theme RenderManifest JSON for Remotion."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ai_brand.models import VerifiedTopic, VideoScriptRecord, VisualAssetType

THEME_PRESETS: dict[str, dict[str, str]] = {
    "clean_light_architectural_grid": {
        "id": "clean_light_architectural_grid",
        "mode": "light",
        "bg": "#FAFAFA",
        "gridStyle": "blueprint",
        "gridColor": "rgba(9, 9, 11, 0.045)",
        "dotColor": "#C8C8D0",
        "textPrimary": "#09090B",
        "textSecondary": "#71717A",
        "accent": "#0055FF",
        "cardBg": "#FFFFFF",
        "captionBg": "rgba(255, 255, 255, 0.92)",
        "captionText": "#11151C",
    },
    "dark_ide_code_walkthrough": {
        "id": "dark_ide_code_walkthrough",
        "mode": "dark",
        "bg": "#0D1117",
        "gridStyle": "engineering",
        "gridColor": "rgba(148, 163, 184, 0.08)",
        "dotColor": "#334155",
        "textPrimary": "#F8FAFC",
        "textSecondary": "#94A3B8",
        "accent": "#38BDF8",
        "cardBg": "#161B22",
        "captionBg": "rgba(15, 23, 42, 0.90)",
        "captionText": "#F8FAFC",
    },
    "product_demo_screen_capture": {
        "id": "product_demo_screen_capture",
        "mode": "light",
        "bg": "#F4F5FB",
        "gridStyle": "dots",
        "gridColor": "#C7CEEA",
        "dotColor": "#C7CEEA",
        "textPrimary": "#1E1B4B",
        "textSecondary": "#64748B",
        "accent": "#4F46E5",
        "cardBg": "#FFFFFF",
        "captionBg": "rgba(255, 255, 255, 0.92)",
        "captionText": "#1E1B4B",
    },
    "editorial_diagram_storytelling": {
        "id": "editorial_diagram_storytelling",
        "mode": "light",
        "bg": "#FBF8F3",
        "gridStyle": "engineering",
        "gridColor": "rgba(28, 25, 23, 0.055)",
        "dotColor": "#D6CFC7",
        "textPrimary": "#1C1917",
        "textSecondary": "#78716C",
        "accent": "#D94E28",
        "cardBg": "#FFFDF9",
        "captionBg": "rgba(255, 253, 249, 0.93)",
        "captionText": "#1C1917",
    },
    "tactile_hardware_explainer": {
        "id": "tactile_hardware_explainer",
        "mode": "light",
        "bg": "#F3F4F7",
        "gridStyle": "engineering",
        "gridColor": "rgba(17, 21, 28, 0.06)",
        "dotColor": "#CBD5E1",
        "textPrimary": "#11151C",
        "textSecondary": "#646B78",
        "accent": "#FF5500",
        "cardBg": "#FFFFFF",
        "captionBg": "rgba(255, 255, 255, 0.92)",
        "captionText": "#11151C",
    },
}


def resolve_theme(style_direction: str) -> dict[str, str]:
    """Match a generated style direction string to a cohesive visual preset."""
    key = style_direction.strip().lower()
    for preset_id, preset in THEME_PRESETS.items():
        if preset_id in key:
            return preset
    if "dark" in key or "code" in key:
        return THEME_PRESETS["dark_ide_code_walkthrough"]
    if "editorial" in key or "diagram" in key:
        return THEME_PRESETS["editorial_diagram_storytelling"]
    if "tactile" in key or "hardware" in key:
        return THEME_PRESETS["tactile_hardware_explainer"]
    if "product" in key or "screen" in key:
        return THEME_PRESETS["product_demo_screen_capture"]
    return THEME_PRESETS["clean_light_architectural_grid"]


_EDITOR_DIRECTIVE_RE = re.compile(
    r"\b(?:show|display|record|highlight|capture|create|displaying|showing|recording|clean screen demonstration of|dynamic text overlay)\b",
    re.IGNORECASE,
)


def _extract_diagram_nodes(text: str, fallback_title: str) -> list[str]:
    """Derive 3 concise diagram node labels from narration/headline text."""
    cleaned = _EDITOR_DIRECTIVE_RE.sub("", text)
    parts = [p.strip() for p in re.split(r"[.,;→\-–]+|\band\b|\bthen\b|\bor\b", cleaned) if p.strip()]
    stop_tail = {"a", "an", "the", "of", "to", "in", "on", "for", "with", "at", "by", "your", "it"}
    nodes: list[str] = []
    for p in parts:
        words = [w for w in re.findall(r"[A-Za-z0-9.+/-]+", p) if w.lower() not in {"a", "an", "the"}]
        if not words:
            continue
        words = words[:3]
        while len(words) > 1 and words[-1].lower() in stop_tail:
            words.pop()
        label = " ".join(words).title()
        if label and label not in nodes and len(words) >= 2:
            nodes.append(label)
        if len(nodes) == 3:
            break
    while len(nodes) < 3:
        defaults = ["Input Prompt", "AI Engine", "Live Output"]
        nodes.append(defaults[len(nodes)])
    return nodes[:3]


def build_render_manifest(
    topic: VerifiedTopic,
    script: VideoScriptRecord,
    job_rel_prefix: str,
    voiceover_duration_sec: float,
    captions: list[dict[str, Any]],
    screenshot_rel_paths: list[str],
    broll_rel_paths: list[str],
    sfx_rel_map: dict[str, str],
    fps: int = 60,
    lead_in_ms: int = 350,
    outro_hold_sec: float = 1.6,
) -> dict[str, Any]:
    """Build the complete JSON props payload passed to Remotion DynamicBrandReel."""
    theme = resolve_theme(script.payload.visual_style_direction)
    total_sec = round(lead_in_ms / 1000.0 + voiceover_duration_sec + outro_hold_sec, 2)
    total_frames = max(int(round(total_sec * fps)), 180)

    storyboard = script.payload.storyboard
    raw_sum = sum(max(s.duration_sec, 1.0) for s in storyboard) or 1.0

    # Allocate scene durations proportionally to cover total_frames (including transition overlap)
    transition_frames = 14
    num_scenes = len(storyboard)
    overlap_total = max(0, (num_scenes - 1) * transition_frames)
    target_sum_frames = total_frames + overlap_total

    scene_durations: list[int] = []
    allocated = 0
    for idx, sc in enumerate(storyboard):
        if idx == num_scenes - 1:
            dur_f = max(90, target_sum_frames - allocated)
        else:
            dur_f = max(90, int(round((max(sc.duration_sec, 1.0) / raw_sum) * target_sum_frames)))
            allocated += dur_f
        scene_durations.append(dur_f)

    scenes_payload: list[dict[str, Any]] = []
    broll_idx = 0
    shot_idx = 0
    prev_layout = ""
    cursor_frame = 0
    sfx_events: list[dict[str, Any]] = []

    for idx, sc in enumerate(storyboard):
        dur_f = scene_durations[idx]
        if idx == 0:
            layout = "kinetic_hook"
        elif idx == num_scenes - 1:
            layout = "cta_lockup"
        elif sc.visual_asset_type in (
            VisualAssetType.SCREEN_RECORDING,
            VisualAssetType.PRODUCT_SCREENSHOT,
        ) and screenshot_rel_paths:
            # Alternate visually so consecutive scenes never repeat identical frames
            if prev_layout == "product_frame" and broll_rel_paths:
                layout = "broll_card"
            elif prev_layout == "broll_card":
                layout = "diagram_flow"
            else:
                layout = "product_frame"
        elif sc.visual_asset_type == VisualAssetType.MOTION_DIAGRAM:
            layout = "diagram_flow" if prev_layout != "diagram_flow" else ("broll_card" if broll_rel_paths else "code_card")
        elif sc.visual_asset_type == VisualAssetType.CODE_WALKTHROUGH:
            layout = "code_card"
        elif broll_rel_paths and prev_layout != "broll_card":
            layout = "broll_card"
        else:
            layout = "diagram_flow"

        media_src = ""
        if layout == "product_frame" and screenshot_rel_paths:
            media_src = screenshot_rel_paths[shot_idx % len(screenshot_rel_paths)]
            shot_idx += 1
        elif layout == "broll_card" and broll_rel_paths:
            media_src = broll_rel_paths[broll_idx % len(broll_rel_paths)]
            broll_idx += 1
        prev_layout = layout

        # Queue subtle SFX at scene entrances
        if idx > 0:
            if layout == "cta_lockup" and "payoff" in sfx_rel_map:
                sfx_events.append({"frame": cursor_frame, "src": sfx_rel_map["payoff"], "volume": 0.30})
            elif layout in ("product_frame", "code_card") and "pop" in sfx_rel_map:
                sfx_events.append({"frame": cursor_frame, "src": sfx_rel_map["pop"], "volume": 0.28})
            elif "transition" in sfx_rel_map:
                sfx_events.append({"frame": cursor_frame, "src": sfx_rel_map["transition"], "volume": 0.26})

        scenes_payload.append(
            {
                "sceneNumber": sc.scene_number,
                "durationFrames": dur_f,
                "layout": layout,
                "headline": sc.on_screen_text.strip() or script.payload.video_title[:28],
                "sublabel": topic.source_name.upper()[:28],
                "narrationSegment": sc.narration_segment,
                "visualNote": sc.visual_instruction,
                "mediaSrc": media_src,
                "diagramNodes": _extract_diagram_nodes(
                    f"{sc.on_screen_text}, {sc.narration_segment}",
                    script.payload.video_title,
                ),
                "codeLines": [
                    f"// {topic.source_name}",
                    f"const topic = {script.payload.video_title!r};",
                    f"await agent.run({sc.on_screen_text!r});",
                ],
            }
        )
        cursor_frame += max(1, dur_f - transition_frames)

    return {
        "fps": fps,
        "width": 1080,
        "height": 1920,
        "durationInFrames": total_frames,
        "transitionFrames": transition_frames,
        "leadInFrames": int(round((lead_in_ms / 1000.0) * fps)),
        "voiceoverCutoffMs": int(round((lead_in_ms / 1000.0 + voiceover_duration_sec) * 1000)) + 250,
        "topicKey": topic.topic_key,
        "title": script.payload.video_title,
        "hook": script.payload.main_hook,
        "sourceDomain": topic.canonical_url.split("/")[2] if "://" in topic.canonical_url else topic.source_name,
        "theme": theme,
        "voiceoverSrc": f"{job_rel_prefix}/voiceover.mp3",
        "bgmSrc": f"{job_rel_prefix}/bgm.wav",
        "sfxEvents": sfx_events,
        "captions": captions,
        "scenes": scenes_payload,
    }
