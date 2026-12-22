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
    """Build a strictly grounded IT Placement Interview prompt focused on retention & clarity."""
    company_note = (
        f"Verified company context: {', '.join(topic.verification.company_tags)} (from source URL only)"
        if topic.verification.evidence_type == "verified_company_experience" and topic.verification.company_tags
        else "General IT placement interview preparation (DO NOT claim a specific company asked this unless present in verified source)"
    )
    return f"""You are writing and storyboarding a high-retention vertical Instagram Reel / YouTube Short for an **IT Placement Interview Preparation** platform helping software engineering students and job seekers crack technical interviews.

TOPIC METADATA:
- Title: {topic.title}
- Source: {topic.source_name}
- Category: {topic.category.value}
- Interview Pattern: {topic.verification.interview_pattern or "Technical Interview"}
- Evidence Type: {topic.verification.evidence_type} ({company_note})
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
1. NEVER invent statistics, benchmarks, percentages, release dates, pricing, or fake company-specific interview experiences.
2. Clearly distinguish verified company interview questions from general interview-preparation concepts.
3. FIRST 3 SECONDS ARE CRITICAL: Scene 1 MUST be a 2.2-3.2 second interview hook (relatable trap, surprising tradeoff, or sharp naive-vs-optimal contrast)—NO slow intro or "Hey guys".
4. Choose the best narrative_structure from: {", ".join(STORYTELLING_STRUCTURES)}. Favor: Hook -> Naive approach (why candidates fail) -> Simple real-world analogy -> Core mechanism/code -> Exact interview keywords to say out loud -> Memorable CTA.
5. Pace scenes purposefully (aim for 10-14 scenes of 3.0s to 4.5s each—every spoken sentence gets a distinct visual animation matching what is being said). Keep narration conversational, energetic, beginner-friendly, and **STRICTLY 115 to 170 words** so the finished Reel is **at least 45-60 seconds** (NEVER write short 50-80 word scripts).
6. End with a natural, memorable 2-3 second payoff CTA (e.g. a follow-up interview question to answer in comments + save for interview prep).
7. Pick ONE voice_name (exact ID only, e.g. "en-US-AndrewMultilingualNeural") from:
   {", ".join(AVAILABLE_FREE_VOICES)}
   (Use an Indian English voice when appropriate for Indian placement audiences.)
8. Pick a topic-appropriate visual_style_direction from (vary across topics):
   {", ".join(STYLE_DIRECTIONS)}
9. Per scene, design visual variety—never repeat consecutive identical animations:
   - Never request the creator's personal face/avatar.
   - Use visual_asset_type thoughtfully (motion_diagram / code_walkthrough for DSA, System Design, CS Fundamentals; product_screenshot/screen_recording when real UI exists; ai_illustration for clean analogies).
   - Set motion_preset (e.g. kinetic_mask_hook, cursor_click_demo, split_comparison, odometer_caliper, packet_flow, code_spotlight, tactile_3d_showcase, ken_burns_push) and visual_mood (energetic, focused, warm, dramatic, clean).
   - If comparing naive vs optimal, set comparison_pair (2 short labels); if showing a verified metric/complexity (e.g. "O(log n)", "4 reads", "80%"), put it concisely in hero_metric.
10. Keep on_screen_text ultra-minimal (1-4 punchy words per scene) leaving clean negative space. Zero HUD clutter or '//' separators.
11. Populate source_references with the exact verified URL(s) and list every factual claim in claims_made for verification.
12. Populate `bilingual_lines` (10-16 crisp short beats covering the full narration) where each item has:
    - `tts_hindi`: natural spoken Hindi in Devanagari. CRITICAL: For any English word that collides with a Hindi word (e.g. "use" → write "यूज़" NOT "use", otherwise TTS reads it as "उसे"; "case" → "केस"; "base" → "बेस"; "user" → "यूज़र"; "key" → "की"; "cache" → "कैश"; "data" → "डेटा"; "or" → "या"/"और"), write it in **phonetic Devanagari** inside `tts_hindi` so `hi-IN-MadhurNeural` pronounces it correctly as Hinglish! Keep on-screen `hinglish` in clean Roman script.
    - `hinglish`: verbatim Roman Hinglish primary caption (<=6 words per beat, matching spoken audio 1:1).
    - `english`: complete, accurate English translation of that exact beat.
    - `keywords`: 1-3 key English technical terms in `hinglish` to highlight in mint.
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
