"""Builds topic-specific multi-theme, interactive RenderManifest JSON for Remotion."""

from __future__ import annotations

import math
import re
from typing import Any

from ai_brand.models import StoryboardScene, VerifiedTopic, VideoScriptRecord, VisualAssetType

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
        "captionBg": "rgba(255, 255, 255, 0.94)",
        "captionText": "#11151C",
        "fontStyle": "sans",
    },
    "braun_swiss_orange": {
        "id": "braun_swiss_orange",
        "mode": "light",
        "bg": "#F3F4F7",
        "gridStyle": "engineering",
        "gridColor": "rgba(17, 21, 28, 0.06)",
        "dotColor": "#CBD5E1",
        "textPrimary": "#11151C",
        "textSecondary": "#646B78",
        "accent": "#FF5500",
        "cardBg": "#FFFFFF",
        "captionBg": "rgba(255, 255, 255, 0.94)",
        "captionText": "#11151C",
        "fontStyle": "sans",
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
        "captionBg": "rgba(15, 23, 42, 0.92)",
        "captionText": "#F8FAFC",
        "fontStyle": "mono",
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
        "captionBg": "rgba(255, 255, 255, 0.94)",
        "captionText": "#1E1B4B",
        "fontStyle": "sans",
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
        "captionBg": "rgba(255, 253, 249, 0.95)",
        "captionText": "#1C1917",
        "fontStyle": "serif",
    },
    "neo_brutalist_zine": {
        "id": "neo_brutalist_zine",
        "mode": "light",
        "bg": "#F7F7F2",
        "gridStyle": "dots",
        "gridColor": "rgba(17, 17, 17, 0.08)",
        "dotColor": "#BDBDB2",
        "textPrimary": "#111111",
        "textSecondary": "#52524B",
        "accent": "#059669",
        "cardBg": "#FFFFFF",
        "captionBg": "rgba(255, 255, 255, 0.95)",
        "captionText": "#111111",
        "fontStyle": "display",
    },
    "d10_tactile_3d": {
        "id": "d10_tactile_3d",
        "mode": "light",
        "bg": "#F3F4F7",
        "gridStyle": "blueprint",
        "gridColor": "rgba(17, 21, 28, 0.05)",
        "dotColor": "#CBD5E1",
        "textPrimary": "#11151C",
        "textSecondary": "#646B78",
        "accent": "#0284C7",
        "cardBg": "#FFFFFF",
        "captionBg": "rgba(255, 255, 255, 0.94)",
        "captionText": "#11151C",
        "fontStyle": "sans",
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
        "captionBg": "rgba(255, 255, 255, 0.94)",
        "captionText": "#11151C",
        "fontStyle": "sans",
    },
}

_EDITOR_DIRECTIVE_RE = re.compile(
    r"\b(?:show|display|record|highlight|capture|create|displaying|showing|recording|clean screen demonstration of|dynamic text overlay)\b",
    re.IGNORECASE,
)


def resolve_theme(style_direction: str) -> dict[str, str]:
    """Match a generated style direction string to an approved curated palette."""
    key = style_direction.strip().lower()
    for preset_id, preset in THEME_PRESETS.items():
        if preset_id in key:
            return preset
    if "dark" in key or "code" in key:
        return THEME_PRESETS["dark_ide_code_walkthrough"]
    if "braun" in key or "orange" in key:
        return THEME_PRESETS["braun_swiss_orange"]
    if "brutal" in key or "zine" in key:
        return THEME_PRESETS["neo_brutalist_zine"]
    if "editorial" in key or "diagram" in key or "paper" in key:
        return THEME_PRESETS["editorial_diagram_storytelling"]
    if "d10" in key or "3d" in key:
        return THEME_PRESETS["d10_tactile_3d"]
    if "tactile" in key or "hardware" in key:
        return THEME_PRESETS["tactile_hardware_explainer"]
    if "product" in key or "screen" in key or "indigo" in key:
        return THEME_PRESETS["product_demo_screen_capture"]
    return THEME_PRESETS["clean_light_architectural_grid"]


def _extract_diagram_nodes(text: str, fallback_title: str) -> list[str]:
    """Derive 3 concise diagram node labels from narration/headline text."""
    filler_opener = re.compile(
        r"^(?:you can use|you can|it sends|it can|this lets you|available through|check your|simply)\s+",
        re.IGNORECASE,
    )
    cleaned = _EDITOR_DIRECTIVE_RE.sub("", text)
    parts = [p.strip() for p in re.split(r"(?<!\d)\.(?!\d)|[,;→\-–]+|\band\b|\bthen\b|\bor\b", cleaned) if p.strip()]
    stop_tail = {"a", "an", "the", "of", "to", "in", "on", "for", "with", "at", "by", "your", "it", "tell", "do", "see", "can", "is", "are", "or"}
    acronyms = {"ai": "AI", "api": "API", "ui": "UI", "llm": "LLM", "chatgpt": "ChatGPT", "macos": "macOS", "sdk": "SDK", "cli": "CLI", "auc": "AUC"}
    nodes: list[str] = []
    for p in parts:
        p_clean = filler_opener.sub("", p).strip()
        words = [w for w in re.findall(r"[A-Za-z0-9'.+/%-]+", p_clean) if w.lower() not in {"a", "an", "the"}]
        if not words:
            continue
        words = words[:3]
        while len(words) > 1 and words[-1].lower() in stop_tail:
            words.pop()
        if len(words) == 1 and words[0].lower() in {"skydive", "it", "this"}:
            continue
        formatted = [
            w if re.match(r"^\d", w) else acronyms.get(w.lower(), re.sub(r"'([A-Z])\b", lambda m: "'" + m.group(1).lower(), w.title()))
            for w in words
        ]
        label = " ".join(formatted)
        if label and label not in nodes and len(words) >= 2:
            nodes.append(label)
        if len(nodes) == 3:
            break
    fallback_words = [w for w in re.findall(r"[A-Za-z0-9.+-]+", fallback_title) if w.lower() not in {"a", "an", "the", "for", "and", "in", "to"}]
    fallback_short = " ".join(fallback_words[:3]).strip()
    defaults = ["Data Input", fallback_short or "AI Engine", "Verified Result"]
    while len(nodes) < 3:
        candidate = defaults[len(nodes)]
        if candidate in nodes:
            candidate = ("Input Data", "Model Step", "Key Outcome")[len(nodes)]
        nodes.append(candidate)
    return nodes[:3]


def _extract_card_details(narration: str, nodes: list[str]) -> list[str]:
    """Derive 3 clean, complete inline phrases for expandable interactive cards."""
    stop_tail = {"a", "an", "the", "of", "to", "in", "on", "for", "with", "at", "by", "your", "or", "is", "are", "and", "it"}
    filler = re.compile(r"^(?:you can use|you can|it sends|available through|it works at)\s+", re.IGNORECASE)
    clauses = [c.strip() for c in re.split(r"[.,;]+|\band\b", narration) if len(c.strip().split()) >= 3]
    details: list[str] = []
    for idx in range(3):
        if idx < len(clauses):
            cleaned = filler.sub("", clauses[idx]).strip()
            words = cleaned.split()[:6]
            while len(words) > 2 and words[-1].lower() in stop_tail:
                words.pop()
            phrase = " ".join(words).strip()
            if phrase:
                details.append(phrase[:1].upper() + phrase[1:])
                continue
        details.append(f"Live mode: {nodes[idx % len(nodes)]}")
    return details


def subdivide_long_scenes(
    storyboard: list[StoryboardScene],
    total_audio_sec: float,
    max_beat_sec: float = 4.6,
) -> list[StoryboardScene]:
    """Split middle scenes so NO scene/animation holds longer than ~4.8 seconds."""
    if len(storyboard) < 3 or max_beat_sec <= 1.5:
        return storyboard

    # Reserve ~3.4s for hook and ~3.4s for CTA when estimating actual middle durations
    mid_target_sec = max(6.0, total_audio_sec - 6.8)
    mid_raw = sum(max(s.duration_sec, 1.0) for s in storyboard[1:-1]) or mid_target_sec
    mid_scale = mid_target_sec / mid_raw
    beat_cycle = [
        "screen_overlay_demo",
        "expandable_cards",
        "voice_stream_wave",
        "packet_flow",
        "split_comparison",
        "cursor_click_demo",
    ]
    weak_titles = {"it works", "live output", "your voice", "navigate through", "it reads same"}

    expanded: list[StoryboardScene] = []
    seen_titles: set[str] = {storyboard[0].on_screen_text.strip().lower()}
    next_num = 1
    for idx, sc in enumerate(storyboard):
        if idx == 0 or idx == len(storyboard) - 1:
            expanded.append(sc.model_copy(update={"scene_number": next_num}))
            next_num += 1
            continue

        est_sec = max(sc.duration_sec, 1.0) * mid_scale
        if est_sec <= max_beat_sec:
            expanded.append(sc.model_copy(update={"scene_number": next_num}))
            next_num += 1
            continue

        num_chunks = max(2, int(math.ceil(est_sec / 4.4)))
        clauses = [c.strip().rstrip(".,;:") for c in re.split(r"(?<=[.,;])\s+", sc.narration_segment) if c.strip()]
        chunk_dur = round(sc.duration_sec / num_chunks, 2)
        nodes = _extract_diagram_nodes(f"{sc.on_screen_text}, {sc.narration_segment}", sc.on_screen_text)

        for k in range(num_chunks):
            sub_narr = clauses[k] if k < len(clauses) else sc.narration_segment
            metric = _extract_hero_metric(sub_narr)
            if k == 0:
                sub_title = sc.on_screen_text.strip()
                sub_preset = sc.motion_preset
                sub_type = sc.visual_asset_type
                sub_prompt = sc.interaction_prompt
                seen_titles.add(sub_title.lower())
            else:
                chosen = "odometer_caliper" if metric else beat_cycle[(idx * 2 + k) % len(beat_cycle)]
                lower_sub = sub_narr.lower()
                if any(kw in lower_sub for kw in ("escape", "take control", "change direction", "interrupt")):
                    chosen = "override_safety_card"
                elif any(kw in lower_sub for kw in ("control + space", "shortcut", "hotkey", "launcher")):
                    chosen = "spotlight_launcher"
                elif any(kw in lower_sub for kw in ("stream", "audio token", "music", "voice")):
                    chosen = "voice_stream_wave"
                elif any(kw in lower_sub for kw in ("see", "click", "browser", "local")):
                    chosen = "screen_overlay_demo"

                preset_titles = {
                    "spotlight_launcher": "Instant Launch",
                    "screen_overlay_demo": "Live UI Control",
                    "expandable_cards": "Key Features",
                    "voice_stream_wave": "Real-Time Stream",
                    "packet_flow": "Live Workflow",
                    "split_comparison": "Before vs After",
                    "odometer_caliper": f"{metric or '10x'} Speed",
                    "override_safety_card": "Stay In Control",
                    "cursor_click_demo": "Interactive Demo",
                }
                candidate_title = nodes[min(k, len(nodes) - 1)]
                clean_fallbacks = [
                    "Fast Execution",
                    "Smart Workflow",
                    "Interactive Step",
                    "Before vs After",
                    "Real Impact",
                    "Key Advantage",
                ]
                if candidate_title.lower() in weak_titles or candidate_title.lower() in seen_titles:
                    candidate_title = preset_titles.get(chosen, "Key Highlight")
                if candidate_title.lower() in seen_titles:
                    candidate_title = next(
                        (t for t in clean_fallbacks if t.lower() not in seen_titles),
                        "Key Highlight",
                    )
                seen_titles.add(candidate_title.lower())

                sub_title = candidate_title
                sub_preset = chosen
                sub_prompt = (
                    sub_narr.rstrip(".,;:")[:42]
                    if chosen in ("cursor_click_demo", "spotlight_launcher")
                    else ""
                )
                sub_type = (
                    VisualAssetType.AI_ILLUSTRATION
                    if chosen == "tactile_3d_showcase"
                    else VisualAssetType.MOTION_DIAGRAM
                    if chosen in ("odometer_caliper", "split_comparison", "packet_flow", "expandable_cards", "voice_stream_wave")
                    else VisualAssetType.SCREEN_RECORDING
                )
            expanded.append(
                sc.model_copy(
                    update={
                        "scene_number": next_num,
                        "duration_sec": max(1.5, chunk_dur),
                        "narration_segment": sub_narr,
                        "on_screen_text": sub_title,
                        "motion_preset": sub_preset,
                        "visual_asset_type": sub_type,
                        "hero_metric": metric or (sc.hero_metric if k == 0 else ""),
                        "interaction_prompt": sub_prompt,
                    }
                )
            )
            next_num += 1
    return expanded


def _extract_hero_metric(text: str) -> str:
    """Return a prominent genuine metric only when explicitly stated in scene text."""
    match = re.search(r"\b(\d+(?:\.\d+)?(?:x|%|ms|s|k|M|B)|\$0|\$\d+)\b", text)
    if match:
        return match.group(1)
    times_match = re.search(r"\b(\d+)\s+times\b", text, re.IGNORECASE)
    return f"{times_match.group(1)}x" if times_match else ""


def _add_sfx_safe(
    events: list[dict[str, Any]],
    frame: int,
    sfx_rel_map: dict[str, str],
    cue_candidates: tuple[str, ...],
    volume: float,
    min_gap_frames: int = 16,
) -> None:
    """Append the first matching SFX cue if spacing from prior SFX is sufficient."""
    src = ""
    for cue in cue_candidates:
        if cue in sfx_rel_map:
            src = sfx_rel_map[cue]
            break
    if not src:
        return
    if any(abs(existing["frame"] - frame) < min_gap_frames for existing in events):
        return
    events.append({"frame": max(0, int(frame)), "src": src, "volume": round(volume, 3)})


def build_render_manifest(
    topic: VerifiedTopic,
    script: VideoScriptRecord,
    job_rel_prefix: str,
    voiceover_duration_sec: float,
    captions: list[dict[str, Any]],
    screenshot_rel_paths: list[str],
    broll_rel_paths: list[str],
    sfx_rel_map: dict[str, str],
    tactile_rel_paths: list[str] | None = None,
    fps: int = 60,
    lead_in_ms: int = 350,
    outro_hold_sec: float = 1.6,
    max_beat_sec: float | None = None,
) -> dict[str, Any]:
    """Build the complete JSON props payload with varied motion presets and synced SFX."""
    theme = resolve_theme(script.payload.visual_style_direction)
    tactile_paths = tactile_rel_paths or []
    total_sec = round(lead_in_ms / 1000.0 + voiceover_duration_sec + outro_hold_sec, 2)
    total_frames = max(int(round(total_sec * fps)), 180)

    storyboard = (
        subdivide_long_scenes(script.payload.storyboard, total_sec, max_beat_sec=max_beat_sec)
        if max_beat_sec is not None
        else script.payload.storyboard
    )
    raw_sum = sum(max(s.duration_sec, 1.0) for s in storyboard) or 1.0
    transition_frames = 10
    num_scenes = len(storyboard)
    overlap_total = max(0, (num_scenes - 1) * transition_frames)
    target_sum_frames = total_frames + overlap_total

    # Keep BOTH hook (0-3.4s) and CTA (2.5-3.4s) disciplined; distribute body narration across middle scenes
    scene_durations: list[int] = [90] * num_scenes
    if num_scenes == 1:
        scene_durations[0] = max(90, target_sum_frames)
    elif num_scenes == 2:
        hook_f = max(135, min(int(round(target_sum_frames * 0.4)), int(round(3.4 * fps))))
        scene_durations = [hook_f, max(90, target_sum_frames - hook_f)]
    else:
        hook_prop = int(round((max(storyboard[0].duration_sec, 1.0) / raw_sum) * target_sum_frames))
        cta_prop = int(round((max(storyboard[-1].duration_sec, 1.0) / raw_sum) * target_sum_frames))
        hook_f = max(135, min(hook_prop, int(round(3.4 * fps))))
        cta_f = max(150, min(cta_prop, int(round(3.4 * fps))))
        scene_durations[0] = hook_f
        scene_durations[-1] = cta_f

        mid_remaining = max(90 * (num_scenes - 2), target_sum_frames - hook_f - cta_f)
        mid_raw_sum = sum(max(storyboard[i].duration_sec, 1.0) for i in range(1, num_scenes - 1)) or 1.0
        mid_alloc = 0
        for idx in range(1, num_scenes - 1):
            if idx == num_scenes - 2:
                dur_f = max(90, mid_remaining - mid_alloc)
            else:
                dur_f = max(90, int(round((max(storyboard[idx].duration_sec, 1.0) / mid_raw_sum) * mid_remaining)))
                mid_alloc += dur_f
            scene_durations[idx] = dur_f

    scenes_payload: list[dict[str, Any]] = []
    broll_idx = 0
    shot_idx = 0
    tactile_idx = 0
    prev_layout = ""
    layout_counts: dict[str, int] = {}
    cursor_frame = 0
    sfx_events: list[dict[str, Any]] = []

    # Subtle opening sub-hit / attention pop in first 3 seconds
    _add_sfx_safe(sfx_events, 4, sfx_rel_map, ("impact_sub", "pop"), volume=0.22)

    transition_cycle = ("fade", "slide", "fade")

    for idx, sc in enumerate(storyboard):
        dur_f = scene_durations[idx]
        preset_hint = sc.motion_preset.strip().lower()
        metric = sc.hero_metric.strip() or _extract_hero_metric(
            f"{sc.on_screen_text} {sc.narration_segment}"
        )
        comp_pair = [c.strip() for c in sc.comparison_pair if c.strip()][:2]

        # Select visually engaging, non-repetitive layout aligned with priority order:
        # 1. Genuine product screenshots -> interactive product_frame
        # 2. Interactive / comparison / metric / packet flow / tactile 3D motion scenes
        # 3. Topic & mood-matched B-roll (never back-to-back)
        if idx == 0:
            layout = "kinetic_hook"
        elif idx == num_scenes - 1:
            layout = "cta_lockup"
        elif sc.visual_asset_type in (
            VisualAssetType.SCREEN_RECORDING,
            VisualAssetType.PRODUCT_SCREENSHOT,
        ) and screenshot_rel_paths:
            if prev_layout == "product_frame":
                layout = "interactive_prompt" if sc.interaction_prompt else ("tactile_3d_card" if tactile_paths else "packet_flow")
            else:
                layout = "product_frame"
        elif preset_hint in (
            "spotlight_launcher",
            "screen_overlay_demo",
            "voice_stream_wave",
            "override_safety_card",
        ):
            layout = preset_hint
        elif preset_hint == "expandable_cards" and prev_layout != "diagram_flow":
            layout = "diagram_flow"
        elif preset_hint == "split_comparison" or len(comp_pair) == 2:
            layout = "split_comparison" if prev_layout != "split_comparison" else "diagram_flow"
        elif preset_hint == "odometer_caliper" or (metric and prev_layout != "metric_odometer" and idx == 1):
            if metric:
                layout = "metric_odometer" if prev_layout != "metric_odometer" else "interactive_prompt"
            else:
                layout = "diagram_flow"
        elif preset_hint == "packet_flow" and prev_layout != "packet_flow":
            layout = "packet_flow"
        elif preset_hint in ("cursor_click_demo", "interactive_prompt") or sc.interaction_prompt:
            if screenshot_rel_paths and prev_layout != "product_frame":
                layout = "product_frame"
            elif prev_layout != "interactive_prompt":
                layout = "interactive_prompt"
            else:
                layout = "diagram_flow"
        elif sc.visual_asset_type == VisualAssetType.AI_ILLUSTRATION and tactile_paths and prev_layout != "tactile_3d_card":
            layout = "tactile_3d_card"
        elif sc.visual_asset_type in (
            VisualAssetType.SCREEN_RECORDING,
            VisualAssetType.PRODUCT_SCREENSHOT,
        ):
            # When external page screenshots are blocked/absent, lead with custom interactive product launcher!
            if max_beat_sec is not None and layout_counts.get("spotlight_launcher", 0) == 0 and idx == 1:
                layout = "spotlight_launcher"
            elif broll_rel_paths and prev_layout not in ("broll_card", "diagram_flow") and layout_counts.get("broll_card", 0) < 1:
                layout = "broll_card"
            elif prev_layout != "diagram_flow":
                layout = "diagram_flow"
            else:
                layout = "screen_overlay_demo"
        elif sc.visual_asset_type == VisualAssetType.MOTION_DIAGRAM:
            if prev_layout == "diagram_flow":
                layout = "packet_flow"
            elif prev_layout == "packet_flow":
                layout = "diagram_flow"
            else:
                layout = "packet_flow"
        elif sc.visual_asset_type == VisualAssetType.CODE_WALKTHROUGH and prev_layout != "code_card":
            layout = "code_card"
        elif broll_rel_paths and prev_layout != "broll_card":
            layout = "broll_card"
        elif tactile_paths and prev_layout != "tactile_3d_card":
            layout = "tactile_3d_card"
        else:
            layout = "packet_flow" if prev_layout != "packet_flow" else "diagram_flow"

        media_src = ""
        supporting_media_src = ""
        if layout == "product_frame" and screenshot_rel_paths:
            media_src = screenshot_rel_paths[shot_idx % len(screenshot_rel_paths)]
            shot_idx += 1
        elif layout == "broll_card" and broll_rel_paths:
            media_src = broll_rel_paths[broll_idx % len(broll_rel_paths)]
            broll_idx += 1
        elif layout == "tactile_3d_card" and tactile_paths:
            media_src = tactile_paths[tactile_idx % len(tactile_paths)]
            tactile_idx += 1
        elif layout == "diagram_flow" and tactile_paths:
            supporting_media_src = tactile_paths[tactile_idx % len(tactile_paths)]
            tactile_idx += 1

        # Global diversity guard: prefer unused topic-safe interactive layouts before repeating ANY middle layout
        if 0 < idx < num_scenes - 1 and max_beat_sec is not None and layout_counts.get(layout, 0) >= 1:
            fallback_pool = [
                "product_frame",
                "screen_overlay_demo",
                "diagram_flow",
                "voice_stream_wave",
                "packet_flow",
                "split_comparison",
                "interactive_prompt",
                "code_card",
                "tactile_3d_card",
                "broll_card",
            ]
            for max_allowed in (0, 1):
                picked = ""
                for candidate in fallback_pool:
                    if candidate == prev_layout or layout_counts.get(candidate, 0) > max_allowed:
                        continue
                    if candidate == "product_frame" and not screenshot_rel_paths:
                        continue
                    if candidate == "broll_card" and (not broll_rel_paths or layout_counts.get("broll_card", 0) >= 1):
                        continue
                    if candidate == "tactile_3d_card" and not tactile_paths:
                        continue
                    picked = candidate
                    break
                if picked:
                    layout = picked
                    break

            if layout == "product_frame":
                media_src = screenshot_rel_paths[shot_idx % len(screenshot_rel_paths)]
                shot_idx += 1
            elif layout == "broll_card":
                media_src = broll_rel_paths[broll_idx % len(broll_rel_paths)]
                broll_idx += 1
            elif layout == "tactile_3d_card":
                media_src = tactile_paths[tactile_idx % len(tactile_paths)]
                tactile_idx += 1
            elif layout == "diagram_flow" and tactile_paths:
                supporting_media_src = tactile_paths[tactile_idx % len(tactile_paths)]
                tactile_idx += 1
            else:
                media_src = ""

        layout_counts[layout] = layout_counts.get(layout, 0) + 1
        prev_layout = layout

        motion_preset = sc.motion_preset.strip() or {
            "kinetic_hook": "kinetic_mask_hook",
            "product_frame": "ken_burns_cursor",
            "interactive_prompt": "cursor_click_demo",
            "split_comparison": "split_comparison",
            "metric_odometer": "odometer_caliper",
            "packet_flow": "interactive_workflow_flow",
            "diagram_flow": "expandable_cards_cursor",
            "code_card": "code_spotlight",
            "tactile_3d_card": "tactile_parallax",
            "broll_card": "ken_burns_push",
            "cta_lockup": "cta_cursor_tap",
        }.get(layout, "smooth_settle")

        # Synchronized scene-entrance & sub-scene interaction SFX
        if idx > 0:
            if layout == "cta_lockup":
                _add_sfx_safe(sfx_events, cursor_frame + 2, sfx_rel_map, ("transition_glide", "transition"), volume=0.22)
                _add_sfx_safe(sfx_events, cursor_frame + 34, sfx_rel_map, ("click", "pop"), volume=0.25)
                _add_sfx_safe(sfx_events, cursor_frame + 52, sfx_rel_map, ("payoff_spark", "payoff"), volume=0.28)
            elif layout in ("product_frame", "interactive_prompt"):
                _add_sfx_safe(sfx_events, cursor_frame + 2, sfx_rel_map, ("transition_shimmer", "transition"), volume=0.22)
                _add_sfx_safe(sfx_events, cursor_frame + 30, sfx_rel_map, ("click", "pop"), volume=0.24)
                _add_sfx_safe(sfx_events, cursor_frame + max(48, dur_f // 2), sfx_rel_map, ("pop_bubble", "pop"), volume=0.22)
            elif layout == "diagram_flow":
                _add_sfx_safe(sfx_events, cursor_frame + 2, sfx_rel_map, ("transition_shimmer", "transition"), volume=0.22)
                _add_sfx_safe(sfx_events, cursor_frame + 26, sfx_rel_map, ("click", "pop"), volume=0.23)
                _add_sfx_safe(sfx_events, cursor_frame + max(60, int(dur_f * 0.40)), sfx_rel_map, ("pop_bubble", "pop"), volume=0.22)
                _add_sfx_safe(sfx_events, cursor_frame + max(96, int(dur_f * 0.70)), sfx_rel_map, ("click_detent", "click"), volume=0.22)
            elif layout == "packet_flow":
                _add_sfx_safe(sfx_events, cursor_frame + 2, sfx_rel_map, ("transition", "transition_glide"), volume=0.22)
                _add_sfx_safe(sfx_events, cursor_frame + 32, sfx_rel_map, ("click", "pop"), volume=0.23)
                _add_sfx_safe(sfx_events, cursor_frame + max(72, int(dur_f * 0.56)), sfx_rel_map, ("tick_glide", "pop_bubble"), volume=0.23)
            elif layout in ("spotlight_launcher", "override_safety_card"):
                _add_sfx_safe(sfx_events, cursor_frame + 2, sfx_rel_map, ("transition_shimmer", "transition"), volume=0.22)
                _add_sfx_safe(sfx_events, cursor_frame + 22, sfx_rel_map, ("click_flap", "click"), volume=0.24)
                _add_sfx_safe(sfx_events, cursor_frame + 42, sfx_rel_map, ("pop_bubble", "payoff_spark"), volume=0.22)
            elif layout in ("screen_overlay_demo", "voice_stream_wave"):
                _add_sfx_safe(sfx_events, cursor_frame + 2, sfx_rel_map, ("transition", "transition_glide"), volume=0.22)
                _add_sfx_safe(sfx_events, cursor_frame + 36, sfx_rel_map, ("tick_riser", "click"), volume=0.23)
            elif layout == "metric_odometer":
                _add_sfx_safe(sfx_events, cursor_frame + 2, sfx_rel_map, ("tick_odometer", "tick_riser", "transition"), volume=0.24)
                _add_sfx_safe(sfx_events, cursor_frame + 34, sfx_rel_map, ("click_detent", "click"), volume=0.25)
            elif layout == "code_card":
                _add_sfx_safe(sfx_events, cursor_frame + 2, sfx_rel_map, ("tick_burst", "click"), volume=0.20)
                _add_sfx_safe(sfx_events, cursor_frame + 32, sfx_rel_map, ("tick_glide", "pop"), volume=0.22)
            else:
                _add_sfx_safe(sfx_events, cursor_frame + 2, sfx_rel_map, ("transition", "transition_whip"), volume=0.22)

        nodes = _extract_diagram_nodes(
            f"{sc.on_screen_text}, {sc.narration_segment}",
            script.payload.video_title,
        )
        card_details = _extract_card_details(sc.narration_segment, nodes)
        if not comp_pair:
            comp_pair = ["Manual Steps", nodes[-1]]

        full_text_l = f"{topic.title} {script.payload.narration}".lower()
        hotkey_label = "Control + Space" if ("skydive" in full_text_l or "macos" in full_text_l) else "Cmd + Space"

        scenes_payload.append(
            {
                "sceneNumber": sc.scene_number,
                "durationFrames": dur_f,
                "layout": layout,
                "motionPreset": motion_preset,
                "transitionPreset": transition_cycle[idx % len(transition_cycle)],
                "headline": sc.on_screen_text.strip() or script.payload.video_title[:28],
                "sublabel": topic.source_name.upper()[:28],
                "narrationSegment": sc.narration_segment,
                "visualNote": sc.visual_instruction,
                "mediaSrc": media_src,
                "supportingMediaSrc": supporting_media_src,
                "interactionPrompt": (sc.interaction_prompt.strip().rstrip(".,;:") or f"Run {topic.title[:34]}"),
                "heroMetric": metric,
                "hotkeyLabel": hotkey_label,
                "comparisonPair": comp_pair,
                "diagramNodes": nodes,
                "cardDetails": card_details,
                "codeLines": [
                    f"// {topic.source_name}",
                    f"const tool = {script.payload.video_title!r};",
                    f"await agent.execute({(sc.on_screen_text or topic.title)!r});",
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
        "narrativeStructure": script.payload.narrative_structure.value,
        "sourceDomain": topic.canonical_url.split("/")[2] if "://" in topic.canonical_url else topic.source_name,
        "theme": theme,
        "voiceoverSrc": f"{job_rel_prefix}/voiceover.mp3",
        "bgmSrc": f"{job_rel_prefix}/bgm.wav",
        "sfxEvents": sorted(sfx_events, key=lambda e: e["frame"]),
        "captions": captions,
        "scenes": scenes_payload,
    }
