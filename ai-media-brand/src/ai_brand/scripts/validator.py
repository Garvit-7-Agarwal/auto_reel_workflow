"""Quality checks and factual claim verification against verified source text."""

from __future__ import annotations

import logging

from google.genai import types

from ai_brand.models import (
    ClaimCheckResult,
    GeneratedScriptPayload,
    ScriptValidationResult,
)
from ai_brand.video.bespoke.gemini_client import generate_content_with_backoff
from ai_brand.video.dual_script_tts import validate_devanagari_tts

logger = logging.getLogger(__name__)

BANNED_FILLER_PHRASES = (
    "hey guys",
    "welcome back to my channel",
    "you won't believe",
    "game changer of the century",
    "replaces every human",
)


def verify_claims_with_gemini(
    api_key: str,
    payload: GeneratedScriptPayload,
    source_text: str,
    verifier_model: str = "gemini-2.5-flash",
    fallback_model: str = "gemini-3.5-flash",
) -> ClaimCheckResult:
    """Verify factual claims strictly for invented stats/company claims using backoff + fallback."""
    if not api_key.strip():
        return ClaimCheckResult(
            passed=True,
            notes=["Skipped LLM claim verification (no GEMINI_API_KEY configured)."],
        )

    prompt = f"""You are a pragmatic fact-checker for an IT Placement & CS Interview educational Reel.
Compare the NARRATION and CLAIMS_MADE against the VERIFIED_SOURCE_TEXT.

VERIFIED_SOURCE_TEXT:
\"\"\"
{source_text}
\"\"\"

NARRATION:
\"\"\"
{payload.narration}
\"\"\"

CLAIMS_MADE:
{payload.claims_made}

Rules:
- Flag ONLY fabricated or unsupported SPECIFIC facts: invented statistics/numbers/percentages, fake company-specific interview claims (claiming a named company asked a question when not in the source), invented pricing, release dates, benchmarks, or non-existent tool features.
- DO NOT flag widely established textbook CS/DSA/System Design/ML definitions (e.g. "gRPC uses HTTP/2", "Memoization is recursive", "Overfitting captures noise", "Sliding Window works on contiguous subarrays") even if a short scraped excerpt or README TOC omits them.
- DO NOT flag harmless conversational hooks, analogies, or general career opinions (e.g. "traditional LeetCode grinding no longer feels sufficient", "save this for interview prep").
- Set passed=true if there are zero fabricated statistics, fake company attributions, or factually false technical statements.
"""
    try:
        resp, used_model = generate_content_with_backoff(
            api_key=api_key,
            contents=prompt,
            primary_model=verifier_model or fallback_model,
            config=types.GenerateContentConfig(
                temperature=0.0,
                response_mime_type="application/json",
                response_json_schema=ClaimCheckResult.model_json_schema(),
            ),
            timeout_ms=60000,
            max_attempts_per_model=2,
            base_backoff_sec=2.0,
        )
        res = ClaimCheckResult.model_validate_json(resp.text)
        if not res.notes:
            res.notes = [f"Verified cleanly via {used_model}."]
        else:
            res.notes.append(f"Verifier model: {used_model}.")
        return res
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {str(exc)[:260]}"
        logger.warning("Claim verification failed across fallback chain: %s", err_msg)
        return ClaimCheckResult(
            passed=False,
            unsupported_claims=["Claim verification call failed; requires manual check."],
            notes=[f"Verifier error: {err_msg}"],
        )


def validate_script(
    payload: GeneratedScriptPayload,
    source_text: str,
    api_key: str = "",
    verifier_model: str = "gemini-2.5-flash",
    run_llm_claim_check: bool = True,
) -> ScriptValidationResult:
    """Run structural, anti-fluff, and factual claim checks on a generated script."""
    issues: list[str] = []
    words = payload.narration.split()
    word_count = len(words)

    if word_count < 100:
        issues.append(f"Narration too short ({word_count} words; expected >= 100 for 40s+ Reel).")
    elif word_count > 260:
        issues.append(f"Narration too long ({word_count} words; expected <= 260 for Reels).")

    if not payload.main_hook.strip():
        issues.append("Missing main_hook.")
    if len(payload.storyboard) < 3:
        issues.append(f"Too few storyboard scenes ({len(payload.storyboard)}; expected >= 3).")
    if not payload.source_references:
        issues.append("Missing source_references.")
    if not payload.hashtags:
        issues.append("Missing hashtags.")

    lower_narration = payload.narration.lower()
    for phrase in BANNED_FILLER_PHRASES:
        if phrase in lower_narration:
            issues.append(f"Disallowed generic/clickbait phrase detected: '{phrase}'.")

    # Validate dual-script pure Devanagari phonetic beats only when explicitly in Hindi mode
    import os
    tts_lang = os.environ.get("TTS_LANGUAGE", "en-IN").strip().lower()
    if tts_lang.startswith("hi"):
        for beat in payload.beats:
            tts_errs = validate_devanagari_tts(beat.tts_devanagari)
            if tts_errs:
                issues.append(f"Beat {beat.beat_id} tts_devanagari invalid: {'; '.join(tts_errs)}")

    if run_llm_claim_check and api_key.strip():
        claim_check = verify_claims_with_gemini(
            api_key=api_key,
            payload=payload,
            source_text=source_text,
            verifier_model=verifier_model,
        )
    else:
        claim_check = ClaimCheckResult(
            passed=True,
            notes=["Deterministic structural check only."],
        )

    if not claim_check.passed:
        issues.append(
            "Unsupported factual claims flagged: "
            + "; ".join(claim_check.unsupported_claims)
        )

    return ScriptValidationResult(
        passed=len(issues) == 0 and claim_check.passed,
        word_count=word_count,
        issues=issues,
        claim_check=claim_check,
    )
