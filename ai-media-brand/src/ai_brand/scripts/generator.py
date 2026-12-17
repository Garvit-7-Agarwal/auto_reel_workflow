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
    "clean_light_architectural_grid (Swiss/Vercel light grid, 60-70% open space, crisp cards)",
    "dark_ide_code_walkthrough (dark terminal/editor focus, syntax highlights, live CLI/code)",
    "product_demo_screen_capture (browser UI walkthrough + crisp callouts + kinetic titles)",
    "editorial_diagram_storytelling (warm paper/serif aesthetic, animated architecture/flow diagrams)",
    "tactile_hardware_explainer (clean 3D/studio aesthetic + bold single metrics)",
)


def build_script_prompt(topic: VerifiedTopic, source_text: str) -> str:
    """Build a strictly grounded prompt from verified source facts only."""
    return f"""You are writing and storyboarding a vertical Instagram Reel for a beginner-friendly AI media brand.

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

STRICT RULES:
1. NEVER invent statistics, benchmarks, percentages, release dates, pricing, or unverified features. If pricing or release details aren't stated in the source, say so honestly or focus on what IS confirmed.
2. Write in simple, natural, conversational English that a curious beginner can understand immediately.
3. Start with a strong, curiosity-driven hook in the first 3 seconds (no generic "Hey guys welcome back").
4. Aim for ~60 to 90 seconds naturally (roughly 140 to 215 spoken words), or shorter if the topic is simple—NEVER pad with filler sentences.
5. Include practical value (what it does, how someone can actually try/use it, or why it matters) and end with a meaningful takeaway or CTA.
6. Pick ONE voice_name (exact ID only, e.g. "en-US-AndrewMultilingualNeural") from:
   {", ".join(AVAILABLE_FREE_VOICES)}
   (Use an Indian English voice when the story is specifically focused on India or Indian users, otherwise choose the best match.)
7. Pick a topic-appropriate visual_style_direction from (and vary styles across topics):
   {", ".join(STYLE_DIRECTIONS)}
8. Never request the creator's personal face/avatar. Prefer screen_recording, product_screenshot, motion_diagram, code_walkthrough, b_roll, or ai_illustration.
9. Keep on_screen_text ultra-minimal (1-4 words per scene). No HUD bars or decorative '//' separators.
10. Populate source_references with the exact verified URL(s) and list every factual claim in claims_made so an independent verifier can check them.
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
