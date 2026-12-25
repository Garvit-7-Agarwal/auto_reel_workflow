"""Gemini-powered structured Reel script, storyboard, and metadata generator."""

from __future__ import annotations

from google import genai
from google.genai import types

from ai_brand.models import GeneratedScriptPayload, ScriptBeat, VerifiedTopic
from ai_brand.video.bespoke.gemini_client import generate_content_with_backoff
from ai_brand.video.dual_script_tts import ensure_pure_devanagari_beats

AVAILABLE_FREE_VOICES = (
    "hi-IN-MadhurNeural (default Hindi/Hinglish male narrator for pure-Devanagari dual-script beats)",
    "en-IN-PrabhatNeural (optional Indian English male narrator when no Devanagari beats are used)",
    "en-IN-NeerjaNeural (optional Indian English female narrator)",
    "en-US-AndrewMultilingualNeural (optional English male tech narrator)",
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
12. Populate `beats` (10-16 crisp, punchy dual-script beats covering the ENTIRE narration in exact spoken order — this drives BOTH audio synthesis AND continuous stage animation!):
    Each beat in `beats` MUST contain:
    - `beat_id`: sequential integer starting at 1 (1, 2, 3, ...).
    - `caption_hinglish`: crisp Romanized Hinglish for on-screen display (4-10 words max per beat; e.g., `"Tumhare paas 1,000 wine bottles hain, aur sirf ek mein zeher hai."`).
    - `caption_english`: short, clean English subtitle underneath (e.g., `"You have 1,000 wine bottles, and only one is poisoned."`).
    - `tts_devanagari`: **100% PURE Devanagari phonetic script** containing **ZERO Latin letters (A-Z, a-z)** and **ZERO raw digits (0-9 or ०-९)**! Every English word, tech term, acronym, variable, and number MUST be written phonetically in Devanagari so `hi-IN-MadhurNeural` pronounces Hinglish effortlessly and naturally:
      * Numbers spelled out: `"1,000"` → `"एक हज़ार"`, `"24"` → `"चौबीस"`, `"10"` → `"दस"`, `"13"` → `"तेरह"`, `"0"` → `"ज़ीरो"`, `"1"` → `"वन"`.
      * English tech terms phonetically: `"wine bottles"` → `"वाइन बॉटल्स"`, `"binary"` → `"बाइनरी"`, `"bitmask"` → `"बिटमास्क"`, `"use"` → `"यूज़"`, `"sorted array"` → `"सॉर्टेड ऐरे"`, `"O(log n)"` → `"ओ ऑफ़ लॉग एन"`, `"API"` → `"ए पी आई"`, `"cache"` → `"कैश"`, `"middle"` → `"मिडिल"`.
    - `visual_cue`: concise, concrete description of what MUST happen visually on stage to the persistent problem objects during this exact line (e.g., `"1,000 wine bottles grid zooms in; bottle #13 glows toxic red with pulsing warning halo"` — never generic templates or bullet lists).
    - `keywords`: 1-3 exact key words/terms present in `caption_hinglish` to highlight in glowing mint.
13. Mirror the beats into `bilingual_lines` left empty (`[]`) — `beats` is now the authoritative dual-script source.
"""


def generate_script_with_gemini(
    api_key: str,
    topic: VerifiedTopic,
    source_text: str,
    primary_model: str = "gemini-2.5-flash",
    fallback_model: str = "gemini-3.5-flash-lite",
) -> tuple[GeneratedScriptPayload, str]:
    """Generate a structured dual-script Reel package via google-genai with backoff."""
    prompt = build_script_prompt(topic, source_text)
    resp, model_name = generate_content_with_backoff(
        api_key=api_key,
        contents=prompt,
        primary_model=primary_model,
        config=types.GenerateContentConfig(
            temperature=0.45,
            response_mime_type="application/json",
            response_json_schema=GeneratedScriptPayload.model_json_schema(),
        ),
        timeout_ms=90000,
    )
    payload = GeneratedScriptPayload.model_validate_json(resp.text)
    # Normalize voice_name to bare ID and ensure '#' prefix on hashtags
    payload.voice_name = payload.voice_name.split()[0].strip() or "hi-IN-MadhurNeural"
    payload.hashtags = [
        tag if tag.startswith("#") else f"#{tag.lstrip('#')}"
        for tag in payload.hashtags
        if tag.strip()
    ]
    if topic.canonical_url not in payload.source_references:
        payload.source_references.insert(0, topic.canonical_url)

    # Validate & auto-repair pure Devanagari across all dual-script beats
    if payload.beats:
        payload.beats = ensure_pure_devanagari_beats(
            payload.beats,
            gemini_api_key=api_key,
            gemini_model=primary_model,
        )
        # Keep displayed voice_name aligned with the actual Hindi neural voice used by dual_script_tts.py
        payload.voice_name = "hi-IN-MadhurNeural"
        # Ensure narration mirrors caption_hinglish if needed
        if not payload.narration.strip():
            payload.narration = " ".join(b.caption_hinglish for b in payload.beats)
    return payload, model_name


def generate_dual_script_for_prompt(
    api_key: str,
    topic_prompt: str,
    primary_model: str = "gemini-2.5-flash",
    target_duration_sec: float = 55.0,
) -> tuple[GeneratedScriptPayload, str]:
    """Generate a standalone dual-script Hinglish package for any arbitrary interview/puzzle prompt."""
    prompt = f"""You are writing a high-retention vertical Instagram Reel script in crisp Hinglish (Hindi + English) for an IT Placement & CS Concepts platform.

TOPIC / PROBLEM TO EXPLAIN:
\"\"\"
{topic_prompt}
\"\"\"

STRICT DUAL-SCRIPT RULES:
1. Target duration: ~{int(target_duration_sec)} seconds (~115 to 170 words total across 10-14 tight, high-energy beats).
2. Storytelling arc: Hook (surprising puzzle/question in first 2.5s) -> Rules/Constraints -> Key Insight -> Step-by-Step Concrete Walkthrough (with actual numbers/objects!) -> Final Answer/Complexity Reveal -> Memorable Save/Comment CTA.
3. For EVERY beat in `beats` (`beat_id` 1..N):
   - `caption_hinglish`: Punchy, natural Romanized Hinglish for on-screen display (5-12 words per beat).
   - `caption_english`: Short, accurate English subtitle underneath (4-11 words).
   - `tts_devanagari`: **100% PURE Devanagari phonetic script** with **ZERO Latin letters (A-Z, a-z)** and **ZERO raw digits (0-9 or ०-९)**!
     Transliterate ALL English/tech terms & spell out ALL numbers in Hindi/phonetic Devanagari:
     * `"1,000"` -> `"एक हज़ार"`, `"24"` -> `"चौबीस"`, `"10"` -> `"दस"`, `"13"` -> `"तेरह"`, `"0"` -> `"ज़ीरो"`, `"1"` -> `"वन"`, `"2"` -> `"टू"`, `"O(log n)"` -> `"ओ ऑफ़ लॉग एन"`.
     * `"wine bottles"` -> `"वाइन बॉटल्स"`, `"poisoned"` -> `"ज़हरीली"`, `"rats"` -> `"चूहे"` or `"रैट्स"`, `"binary"` -> `"बाइनरी"`, `"bit"` -> `"बिट"`, `"sorted array"` -> `"सॉर्टेड ऐरे"`, `"mid"` -> `"मिड"`, `"low"` -> `"लो"`, `"high"` -> `"हाई"`.
   - `visual_cue`: Exact concrete visual transformation of the persistent stage objects during THIS beat (no generic templates or bullet lists).
   - `keywords`: 1-3 exact words/tokens from `caption_hinglish` to highlight in mint.
4. Set `narration` equal to all `caption_hinglish` lines joined cleanly by spaces.
5. Set `voice_name` to `"hi-IN-MadhurNeural"`, `visual_style_direction` to `"bespoke_continuous_simulation"`.
6. Provide at least 3 concise `storyboard` entries summarizing the visual phases, plus `instagram_caption`, `hashtags`, `source_references` (e.g. `["https://en.wikipedia.org/wiki/Binary_search_algorithm"]` or relevant CS docs), and `claims_made`.
"""
    resp, model_name = generate_content_with_backoff(
        api_key=api_key,
        contents=prompt,
        primary_model=primary_model,
        config=types.GenerateContentConfig(
            temperature=0.4,
            response_mime_type="application/json",
            response_json_schema=GeneratedScriptPayload.model_json_schema(),
        ),
        timeout_ms=90000,
    )
    payload = GeneratedScriptPayload.model_validate_json(resp.text)
    payload.voice_name = "hi-IN-MadhurNeural"
    payload.visual_style_direction = "bespoke_continuous_simulation"
    payload.hashtags = [
        tag if tag.startswith("#") else f"#{tag.lstrip('#')}"
        for tag in payload.hashtags
        if tag.strip()
    ]
    # Re-number beat IDs cleanly starting at 1 and enforce pure Devanagari
    normalized_beats: list[ScriptBeat] = []
    for i, b in enumerate(payload.beats, start=1):
        normalized_beats.append(b.model_copy(update={"beat_id": i}))
    payload.beats = ensure_pure_devanagari_beats(
        normalized_beats,
        gemini_api_key=api_key,
        gemini_model=primary_model,
    )
    payload.narration = " ".join(b.caption_hinglish.strip() for b in payload.beats)
    return payload, model_name
