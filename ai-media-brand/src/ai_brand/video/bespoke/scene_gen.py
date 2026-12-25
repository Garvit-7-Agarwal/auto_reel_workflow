"""Stage 2: Bespoke self-contained HTML5 Canvas 2D + SVG sprite scene generator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from google.genai import types

from ai_brand.video.bespoke.gemini_client import extract_code_block, generate_content_with_backoff
from ai_brand.video.bespoke.storyboard_gen import ContinuousStoryboard

REEL_KIT_PATH = Path(__file__).parent / "reel_kit.js"


def load_reel_kit_js() -> str:
    return REEL_KIT_PATH.read_text(encoding="utf-8")


def _wrap_self_contained_html(
    generated_js_or_html: str,
    storyboard: ContinuousStoryboard,
    aligned_beats: list[dict[str, Any]],
    aligned_words: list[dict[str, Any]],
    duration_sec: float,
) -> str:
    """Inject reel_kit.js + authoritative JSON data cleanly if Gemini omitted or wrapped tags."""
    raw = extract_code_block(generated_js_or_html, lang="html")
    # Ensure injected data placeholders are always populated with exact Python-measured JSON
    reel_kit_src = load_reel_kit_js()
    data_bootstrap = (
        "<script>\n"
        f"{reel_kit_src}\n"
        f"window.__DURATION_SEC = {duration_sec:.3f};\n"
        f"window.__STORYBOARD = {json.dumps(storyboard.model_dump(), ensure_ascii=False)};\n"
        f"window.__BEATS = {json.dumps(aligned_beats, ensure_ascii=False)};\n"
        f"window.__WORDS = {json.dumps(aligned_words, ensure_ascii=False)};\n"
        "</script>"
    )

    if "/*__INJECT_REEL_KIT__*/" in raw:
        raw = raw.replace("/*__INJECT_REEL_KIT__*/", data_bootstrap)
    elif "<script src=\"./reel_kit.js\"></script>" in raw:
        raw = raw.replace('<script src="./reel_kit.js"></script>', data_bootstrap)
    elif "</head>" in raw:
        raw = raw.replace("</head>", f"{data_bootstrap}\n</head>", 1)
    else:
        raw = f"<!DOCTYPE html><html><head><meta charset='utf-8'>{data_bootstrap}</head><body style='margin:0;background:#0A0F14;overflow:hidden'>{raw}</body></html>"

    # Guard against accidental external CDN dependencies failing offline
    return raw


def generate_bespoke_scene_html(
    api_key: str,
    topic_title: str,
    storyboard: ContinuousStoryboard,
    aligned_beats: list[dict[str, Any]],
    aligned_words: list[dict[str, Any]],
    duration_sec: float,
    out_path: Path,
    gemini_model: str = "gemini-2.5-flash",
) -> Path:
    """Generate a deterministic, self-contained `scene.html` driven strictly by `window.renderFrame(t)`."""
    # Ensure we ALSO prevent `scene.html` from calling wrong singular APIs or hiding errors
    kit_api_summary = """
Available global `window.ReelKit` SDK (EXACT method names — NEVER invent aliases like drawCaption!):
- `ReelKit.PALETTE`: { bgTop, bgMid, bgBottom, panel, panelSolid, strokeIdle, strokeBright, mint, mintBright, cyan, amber, orange, red, green, indigo, violet, textHi, textMid, textDim, captionUpcoming }
- Math: `ReelKit.clamp(v,min,max)`, `ReelKit.lerp(a,b,t)`, `ReelKit.invLerp(a,b,v)`, `ReelKit.easeOutCubic(t)`, `ReelKit.easeInOutCubic(t)`, `ReelKit.easeOutBack(t)`, `ReelKit.spring(t)`, `ReelKit.beatProgress(t, beat)`, `ReelKit.seededRandom(seed)`, `ReelKit.hexToRgba(hex,alpha)`, `ReelKit.lerpColor(hexA,hexB,t)`
- Drawing:
  - `ReelKit.drawBackground(ctx, { accentColor, glowX, glowY, glowR, glowAlpha, nightMix })`
  - `ReelKit.roundedRectPath(ctx, x, y, w, h, r)`
  - `ReelKit.drawRoundedCard(ctx, x, y, w, h, r, fill, stroke, lineWidth)`
  - `ReelKit.drawGlow(ctx, x, y, radius, color, alpha)`
  - `ReelKit.drawHeaderHUD(ctx, { seriesLabel, badgeText, phaseLabel, phaseColor, totalSegments, activeSegment, segmentProgress })`
  - `ReelKit.drawCounterCard(ctx, x, y, w, h, label, value, accentColor)`
  - `ReelKit.drawArrow(ctx, x1, y1, x2, y2, color, lineWidth, headLen, dashed)`
  - `ReelKit.drawDashedWire(ctx, points, t, color, lineWidth, speed)`
  - `ReelKit.drawParticleStream(ctx, x1, y1, x2, y2, t, count, color, radius, speed)`
  - `ReelKit.cameraTransform(ctx, cx, cy, zoom, panX, panY, rotRad)`
  - `ReelKit.preloadSvgSprites(window.__STORYBOARD.svg_sprites)` -> pass the ARRAY OF OBJECTS from storyboard, NOT string names!
  - `ReelKit.drawSvgSprite(ctx, id, x, y, w, h, { alpha, rot, flipX, tintGlow, glowBlur })`
  - `ReelKit.findActiveBeat(t, window.__BEATS)` -> returns `{ beat, index }` (each beat has `.caption_hinglish`, `.caption_english`, `.start_s`, `.end_s`, `.words`)
  - `ReelKit.drawCaptions(ctx, t, window.__BEATS, window.__WORDS, accentColor)` (PLURAL! ALWAYS call LAST!)

ALREADY INJECTED globals you MUST use (do NOT re-hardcode or alter timestamps!):
- `window.__DURATION_SEC` (number, seconds)
- `window.__STORYBOARD` (full ContinuousStoryboard JSON including `.svg_sprites`, `.hud_counters`, `.timeline_states`)
- `window.__BEATS` (array of beats with `.beat_id`, `.start_s`, `.end_s`, `.caption_hinglish`, `.caption_english`, `.words`)
- `window.__WORDS` (array of aligned words)
"""

    prompt = f"""You are an elite creative coder and motion designer. Write a SINGLE, COMPLETE, SELF-CONTAINED HTML file implementing a continuous, richly illustrated, smooth HTML5 Canvas 2D + SVG sprite explainer animation for Instagram Reels (`1080x1920 @ 30fps`).

CRITICAL ANTI-STATIC RULE:
- Do NOT draw one fixed unchanging dashboard across the whole video! Every major story phase MUST **dramatically transform the stage** (e.g. full-stage hero zoom, isolating ONE key item big in center, flowing droplets/arrows/beams, night-to-day sky transition with moon/sun arc, giant binary bit cards flipping, dramatic final reveal card!). Make every frame of an 8-frame contact sheet instantly distinguishable with unmistakable visual progression!
- Do NOT wrap `renderFrame` in a silent `try/catch` that swallows errors. Let code be clean and exact.

TOPIC: {topic_title}
DURATION: {duration_sec:.2f}s

STORYBOARD (follow every single beat's continuous object-state evolution 1-to-1!):
{json.dumps(storyboard.model_dump(), ensure_ascii=False, indent=2)}

{kit_api_summary}

MANDATORY ENGINEERING CONTRACT:
1. Place the exact marker `/*__INJECT_REEL_KIT__*/` inside `<head>` (nothing else for loading ReelKit — our pipeline replaces that marker with `reel_kit.js` + the JSON globals).
2. Create `<canvas id="stage" width="1080" height="1920"></canvas>` styled `margin:0; padding:0; background:#0A0F14; overflow:hidden; display:block;`.
3. Define `window.renderFrame = function(t) {{ ... }}`:
   - **100% deterministic pure function of `t` (seconds)**. NO `requestAnimationFrame` auto-loop, NO `Date.now()`, NO `Math.random()` (use `ReelKit.seededRandom(seed)`!).
   - Draw in this exact order every frame:
     a. `ReelKit.drawBackground(ctx, ...)` (smoothly shift `accentColor` / `nightMix` across beats!)
     b. Stage simulation zone **`y = 355` to `y = 1410`**, **`x = 95` to `x = 945`** (CRITICAL: keep ALL critical objects, labels, diagrams, and counters inside `x = 95..945` and `y = 340..1410` so nothing EVER collides with Header HUD `y=90..230`, Counter Cards `y=240..330`, Instagram right-side icons `x>960`, or Captions `y=1456..1660`!).
     c. Animate the **actual concrete objects from this topic** continuously from beat to beat! Use smooth `lerp`, `easeOutCubic`, `easeInOutCubic`, `spring`, particle streams, dashed wires, SVG sprites via `drawSvgSprite`, glowing halos, zoom/pan transforms, binary bit flips, live counters, day/night sky transitions, and crisp bold vector typography.
     d. Ensure **clear high-contrast labels** (minimum font size `18px`, crisp dark backing pills behind text drawn over busy areas, zero overlapping text!).
     e. Draw `ReelKit.drawHeaderHUD(ctx, ...)` AND 2–3 compact `ReelKit.drawCounterCard(...)` widgets at `y = 236` (`h = 78`, fitting cleanly inside `x = 90..950`).
     f. Draw `ReelKit.drawCaptions(ctx, t, window.__BEATS, window.__WORDS, phaseColor)` LAST on top of everything.
4. Preload SVG sprites asynchronously and set `window.__ready = true` ONLY after sprites finish loading and `window.renderFrame(0)` executes cleanly:
   ```js
   window.__ready = false;
   ReelKit.preloadSvgSprites(window.__STORYBOARD.svg_sprites).then(() => {{
     window.renderFrame(0);
     window.__ready = true;
   }}).catch(() => {{
     window.renderFrame(0);
     window.__ready = true;
   }});
   ```
5. ZERO external fonts/CDNs/scripts/images. Use system/fallback fonts (`"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif` and `"JetBrains Mono", "SF Mono", Menlo, monospace`).
6. Keep your code **clean, modular, and concise (around 220–360 lines total)** so it never truncates and renders instantaneously! Check every variable name, closing brace, array bounds, and `ctx.save()`/`ctx.restore()` balance.
7. Output ONLY the complete HTML file starting with `<!DOCTYPE html>` and ending with `</html>`. No prose explanations.
"""

    resp, _used_model = generate_content_with_backoff(
        api_key=api_key,
        contents=prompt,
        primary_model=gemini_model,
        config=types.GenerateContentConfig(
            temperature=0.35,
            max_output_tokens=32768,
            thinking_config=types.ThinkingConfig(thinking_budget=1024),
        ),
        timeout_ms=120000,
    )
    html = _wrap_self_contained_html(resp.text, storyboard, aligned_beats, aligned_words, duration_sec)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return out_path


def repair_scene_html(
    api_key: str,
    topic_title: str,
    current_html: str,
    storyboard: ContinuousStoryboard,
    aligned_beats: list[dict[str, Any]],
    aligned_words: list[dict[str, Any]],
    duration_sec: float,
    error_feedback: str,
    out_path: Path,
    contact_sheet_png: Path | None = None,
    gemini_model: str = "gemini-2.5-flash",
) -> Path:
    """Self-healing pass: feed JS errors, deterministic issues, Vision critique & current HTML to Gemini."""
    # Strip the huge inlined reel_kit/data script block to save tokens while giving the full scene code
    compact_html = current_html
    start_idx = compact_html.find("<script>\n/**\n * reel_kit.js")
    if start_idx >= 0:
        end_idx = compact_html.find("</script>", start_idx)
        if end_idx > start_idx:
            compact_html = compact_html[:start_idx] + "/*__INJECT_REEL_KIT__*/" + compact_html[end_idx + len("</script>"):]

    contents: list[Any] = [
        f"""You are fixing a bespoke HTML5 Canvas 2D + SVG sprite Reel (`scene.html`) for topic: **{topic_title}**.

EXACT ERRORS / QA CRITIQUE TO FIX (fix ALL of them thoroughly!):
\"\"\"
{error_feedback}
\"\"\"

REMEMBER:
- Keep `/*__INJECT_REEL_KIT__*/` in `<head>` (do not remove it — it injects `ReelKit`, `window.__STORYBOARD`, `window.__BEATS`, `window.__WORDS`, `window.__DURATION_SEC`).
- Use the EXACT `ReelKit` method names:
  * `ReelKit.drawHeaderHUD(ctx, {{ seriesLabel, badgeText, phaseLabel, phaseColor, totalSegments, activeSegment, segmentProgress }})`
  * `ReelKit.drawCounterCard(ctx, x, y, w, h, label, value, accentColor)`
  * `ReelKit.preloadSvgSprites(window.__STORYBOARD.svg_sprites)` (pass the storyboard object array, NOT string IDs!)
  * `ReelKit.drawCaptions(ctx, t, window.__BEATS, window.__WORDS, phaseColor)` (PLURAL `drawCaptions`! NEVER `drawCaption`!)
- Keep ALL visual objects inside safe area `x = 95..945`, `y = 340..1410`. Header HUD stays in `y = 90..225`, Counter cards in `y = 236..314`, Captions stay in `y = 1456..1660`.
- Dramatically vary camera focus, scale, and stage composition across story phases (hero zoom, isolated big diagram, glowing particles, night-to-day arc, crisp big final reveal card) so every beat looks distinctly alive — NEVER one static dashboard!
- Keep `window.renderFrame(t)` 100% deterministic, zero `console.error`, zero uncaught exceptions, zero overlapping labels!
- Keep `window.__ready = true` set after `ReelKit.preloadSvgSprites(window.__STORYBOARD.svg_sprites).then(...)` and `window.renderFrame(0)`.
- Keep code concise and complete (~220–380 lines total) ending strictly with `</html>`.
- Output ONLY the complete patched HTML file (starting with `<!DOCTYPE html>`).

CURRENT `scene.html`:
```html
{compact_html}
```"""
    ]
    if contact_sheet_png and contact_sheet_png.exists():
        contents.append(types.Part.from_bytes(data=contact_sheet_png.read_bytes(), mime_type="image/png"))

    resp, _used_model = generate_content_with_backoff(
        api_key=api_key,
        contents=contents,
        primary_model=gemini_model,
        config=types.GenerateContentConfig(
            temperature=0.25,
            max_output_tokens=32768,
            thinking_config=types.ThinkingConfig(thinking_budget=1024),
        ),
        timeout_ms=120000,
    )
    patched = _wrap_self_contained_html(resp.text, storyboard, aligned_beats, aligned_words, duration_sec)
    out_path.write_text(patched, encoding="utf-8")
    return out_path
