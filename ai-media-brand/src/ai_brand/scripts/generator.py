"""Gemini-powered structured Reel script, storyboard, and metadata generator."""

from __future__ import annotations

from google import genai
from google.genai import types

from ai_brand.models import GeneratedScriptPayload, VerifiedTopic

AVAILABLE_FREE_VOICES = (
    "en-US-AndrewMultilingualNeural (energetic, warm male tech narrator)",
    "en-US-EmmaMultilingualNeural (clear, friendly female explainer)",
    "en-IN-PrabhatNeural (natural Indian English male narrator)",
    "en-IN-NeerjaNeural (natural Indian English female narrator)",
)

STYLE_DIRECTIONS = (
    "clean_light_architectural_grid (Vercel/Swiss cobalt grid, 60-70% open space, crisp animated cards)",
    "braun_swiss_orange (Alabaster hardware lab, vernier/metric counters, #FF5500 laser accents)",
    "dark_ide_code_walkthrough (dark terminal/editor focus, syntax highlight glide, live CLI/code)",
    "product_demo_screen_capture (browser UI walkthrough + cursor click simulator + kinetic reveals)",
    "editorial_diagram_storytelling (warm paper/serif aesthetic, animated architecture/flow traces)",
    "neo_brutalist_zine (off-white dot-grid, punchy split before/after comparison cards)",
    "d10_tactile_3d (photorealistic tactile 3D hardware/studio aesthetic paired with bold single metrics)",
)

STORYTELLING_STRUCTURES = (
    "result_first_reveal (start with the finished output or capability first, then show how it works)",
    "problem_vs_solution (start with the real developer/user friction, then reveal the faster workflow)",
    "live_demo_walkthrough (hook with curiosity, step through genuine product UI, end with takeaway)",
    "curiosity_explainer (open with a surprising verified question/stat, unpack visually, close with CTA)",
)


def build_script_prompt(topic: VerifiedTopic, source_text: str) -> str:
    """Build a strictly grounded prompt focused on retention, clarity, and visual storytelling."""
    return f"""You are writing and storyboarding a high-retention vertical Instagram Reel / YouTube Short for a beginner-friendly AI media brand.

TOPIC METADATA:
- Title: {topic.title}
- Source: {topic.source_name}
- Category: {topic.category.value}
- Verified URL: {topic.canonical_url}
- Availability: {topic.verification.availability}
- Pricing Signal: {topic.verification.pricing_tier}
- India Relevance: {topic.verification.india_relevance_note}
- Recommended Format Hint: {topic.suggested_format}

VERIFIED SOURCE CONTENT (USE ONLY FACTS FOUND HERE OR IN TOPIC METADATA ABOVE):
\"\"\"
{source_text}
\"\"\"

STRICT GROUNDING & RETENTION RULES:
1. NEVER invent statistics, benchmarks, percentages, release dates, pricing, or unverified features.
2. FIRST 3 SECONDS ARE CRITICAL: Scene 1 MUST be a 2.2-3.2 second curiosity hook (bold factual question, surprising verified output, or sharp before-vs-after contrast)—NO slow intro or "Hey guys".
3. Choose the best narrative_structure from: {", ".join(STORYTELLING_STRUCTURES)}. Vary storytelling across topics—whenever possible, show the result before explaining how it works.
4. Pace scenes purposefully (aim for 7-12 scenes of 2.0s to 4.5s each—never let one visual animation sit unchanged past 5 seconds). Keep narration conversational, energetic, simple English (~130-210 words when depth justifies it, shorter if simple; never pad).
5. End with a natural, memorable 2-3 second payoff CTA grounded in practical value.
6. Pick ONE voice_name (exact ID only, e.g. "en-US-AndrewMultilingualNeural") from:
   {", ".join(AVAILABLE_FREE_VOICES)}
   (Use an Indian English voice when the story focuses on India or Indian audiences.)
7. Pick a topic-appropriate visual_style_direction from (vary across topics):
   {", ".join(STYLE_DIRECTIONS)}
8. Per scene, design visual variety—never repeat consecutive identical animations:
   - Never request the creator's personal face/avatar.
   - Use visual_asset_type thoughtfully (product_screenshot/screen_recording first when real UI exists, then motion_diagram, code_walkthrough, ai_illustration for tactile 3D metaphors, or b_roll when it matches scene mood).
   - Set motion_preset (e.g. kinetic_mask_hook, cursor_click_demo, split_comparison, odometer_caliper, packet_flow, code_spotlight, tactile_3d_showcase, ken_burns_push) and visual_mood (energetic, focused, warm, dramatic, clean).
   - If the source provides a genuine verified metric/number, put it concisely in hero_metric (e.g. "10x", "$0"); if comparing before vs after, set comparison_pair (2 short labels); if showing typing/UI prompt, set interaction_prompt to a truthful realistic example.
9. Keep on_screen_text ultra-minimal (1-4 punchy words per scene) leaving 60-70% clean negative space. Zero HUD bars or '//' separators.
10. Populate source_references with the exact verified URL(s) and list every factual claim in claims_made for verification.
"""


def generate_script_with_gemini(
    api_key: str,
    topic: VerifiedTopic,
    source_text: str,
    primary_model: str = "gemini-3.5-flash-lite",
    fallback_model: str = "gemini-3.1-flash-lite",
) -> tuple[GeneratedScriptPayload, str]:
    """Generate a structured Reel script package via google-genai."""
    if not api_key.strip():
        raise ValueError("GEMINI_API_KEY is empty. Add it to ai-media-brand/.env")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=35000),
    )
    prompt = build_script_prompt(topic, source_text)

    last_error: Exception | None = None
    for model_name in (primary_model, fallback_model):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.4,
                    response_mime_type="application/json",
                    response_json_schema=GeneratedScriptPayload.model_json_schema(),
                ),
            )
            payload = GeneratedScriptPayload.model_validate_json(response.text)
            # Normalize voice_name to bare ID and ensure '#' prefix on hashtags
            payload.voice_name = payload.voice_name.split()[0].strip()
            payload.hashtags = [
                tag if tag.startswith("#") else f"#{tag.lstrip('#')}"
                for tag in payload.hashtags
                if tag.strip()
            ]
            if topic.canonical_url not in payload.source_references:
                payload.source_references.insert(0, topic.canonical_url)
            return payload, model_name
        except Exception as exc:
            last_error = exc

    raise RuntimeError(f"Gemini script generation failed: {last_error}")
