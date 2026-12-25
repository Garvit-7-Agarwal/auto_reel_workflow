"""Stage 1: Continuous Object-State Storyboard Generator (`storyboard.json`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from google.genai import types
from pydantic import BaseModel, Field

from ai_brand.video.bespoke.gemini_client import generate_content_with_backoff


class SvgSpriteSpec(BaseModel):
    id: str = Field(description="Short snake_case sprite ID, e.g. wine_bottle, rat_alive, binary_chip")
    viewBox: str = Field(default="0 0 128 128")
    svg_markup: str = Field(description="Clean self-contained inline SVG markup (high-contrast on dark background)")
    description: str = Field(description="What domain object this sprite depicts")


class HudCounterSpec(BaseModel):
    id: str
    label: str
    initial_value: str
    color: str = "#48C0D8"


class BeatTimelineState(BaseModel):
    beat_id: int
    start_s: float
    end_s: float
    stage_pill: str = Field(description="Short uppercase pill text like 'PROBLEM · 1000 BOTTLES'")
    phase_color: str = Field(default="#48E0B0")
    camera_focus: str = Field(description="How camera zooms/pans smoothly during this beat")
    persistent_object_actions: str = Field(
        description="Exact continuous transformation of the topic's hero objects during this exact beat"
    )
    active_counters: dict[str, str] = Field(
        default_factory=dict,
        description="Updated values for HUD counter cards during this beat",
    )
    transition_mood: str = Field(default="focused", description="problem | analogy | mechanism | reveal | cta")


class ContinuousStoryboard(BaseModel):
    topic_title: str
    series_label: str = "SYSTEM LAB"
    topic_badge: str = Field(description="Short header right badge, e.g. 'PUZZLE · 01' or 'DSA · O(log n)'")
    theme_accent: str = Field(default="#30C090")
    hero_entities: list[str] = Field(
        description="Concrete, unique domain objects belonging strictly to THIS topic"
    )
    svg_sprites: list[SvgSpriteSpec]
    hud_counters: list[HudCounterSpec] = Field(default_factory=list)
    timeline_states: list[BeatTimelineState]


def generate_continuous_storyboard(
    api_key: str,
    topic_title: str,
    topic_description: str,
    aligned_beats: list[dict[str, Any]],
    out_path: Path | None = None,
    gemini_model: str = "gemini-2.5-flash",
) -> ContinuousStoryboard:
    """Design a 100% bespoke continuous object-state storyboard mapped 1-to-1 to audio beats."""
    compact_beats = [
        {
            "beat_id": b["beat_id"],
            "start_s": b["start_s"],
            "end_s": b["end_s"],
            "caption_hinglish": b["caption_hinglish"],
            "caption_english": b["caption_english"],
            "visual_cue": b["visual_cue"],
        }
        for b in aligned_beats
    ]

    prompt = f"""You are a senior motion-graphics director designing a bespoke, continuous 2D Canvas + SVG animated Instagram Reel (`1080x1920`, dark obsidian `#0A0F14` -> `#141F38` canvas with crisp neon mint `#48E0B0`, cyan `#48C0D8`, amber `#F0A830`, red `#F06048`, indigo `#5B7CFA`, violet `#9B7BFF`).

TOPIC: {topic_title}
DETAILS: {topic_description}

EXACT AUDIO BEATS (with measured timestamps from real voiceover):
{json.dumps(compact_beats, ensure_ascii=False, indent=2)}

DESIGN RULES (CRITICAL — ZERO GENERIC TEMPLATES):
1. Design a **continuous visual stage** (`y = 250` to `y = 1410`, leaving `y = 0..240` for Header HUD and `y = 1450..1670` for safe-zone captions, plus `x = 90..950` horizontal safe zone for IG right-side buttons).
2. `hero_entities`: Invent concrete objects ONLY from this exact topic!
   - If it's a poisoned wine puzzle -> actual wine bottles (1,000 grid), poisoned bottle glowing toxic red, 24h clock, 10 rats in numbered slots, binary bit boxes (e.g. Bottle #13 = `0000001101`), droplets/feeding streams, night-to-day transition, dead (`1`) vs alive (`0`) rats, reconstructed binary answer!
   - If it's Binary Search -> actual sorted array cells with real integers, `LOW` / `MID` / `HIGH` sliding pointer brackets, eliminated halves dimming/dropping, search counter (`O(log n)` steps vs `O(n)`).
   - **STRICTLY BANNED**: generic round tables, corporate office people, stick figures, generic boxes with bullets, or reusing layouts from unrelated topics!
3. `svg_sprites`: Produce 3-6 crisp, high-contrast, flat/2.5D inline SVG sprites (`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">...</svg>`) tailored to this exact topic (with gradients/clean strokes, visible on dark `#0E1626` background). Keep each SVG compact (< 25 lines, clean geometry, NO `<image>`, NO external URLs, NO scripts).
4. `hud_counters`: 2-3 compact live counter cards relevant to this exact topic (e.g. `BOTTLES: 1000`, `RATS: 10`, `TIME: 24H` OR `RANGE: 0..15`, `MID: 7`, `STEPS: 1`).
5. `timeline_states`: Exactly ONE entry per beat in `compact_beats`, using the EXACT `beat_id`, `start_s`, and `end_s`. Describe how the **same persistent objects stay on stage and smoothly evolve** (zoom, morph, split, glow, transfer droplets, shift day/night, eliminate halves, reveal answer) from `00:00` to the final second!
"""

    resp, _used_model = generate_content_with_backoff(
        api_key=api_key,
        contents=prompt,
        primary_model=gemini_model,
        config=types.GenerateContentConfig(
            temperature=0.35,
            max_output_tokens=16384,
            response_mime_type="application/json",
            response_json_schema=ContinuousStoryboard.model_json_schema(),
        ),
        timeout_ms=90000,
    )
    sb = ContinuousStoryboard.model_validate_json(resp.text)
    # Guard against truncated inline SVG strings
    clean_sprites = []
    for sp in sb.svg_sprites:
        markup = sp.svg_markup.strip()
        if "</svg>" not in markup and not markup.endswith("/>"):
            continue
        if "<svg" not in markup:
            markup = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{sp.viewBox}">{markup}</svg>'
        clean_sprites.append(sp.model_copy(update={"svg_markup": markup}))
    sb.svg_sprites = clean_sprites
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(sb.model_dump_json(indent=2), encoding="utf-8")
    return sb
