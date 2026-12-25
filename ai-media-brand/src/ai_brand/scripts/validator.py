"""Quality checks and factual claim verification against verified source text."""

from __future__ import annotations

from google import genai
from google.genai import types

from ai_brand.models import (
    ClaimCheckResult,
    GeneratedScriptPayload,
    ScriptValidationResult,
)
from ai_brand.video.dual_script_tts import validate_devanagari_tts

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
    verifier_model: str = "gemini-3.1-flash-lite",
    fallback_model: str = "gemini-3.5-flash-lite",
) -> ClaimCheckResult:
    """Verify every factual claim in the narration against the source text."""
    if not api_key.strip():
        return ClaimCheckResult(
            passed=True,
            notes=["Skipped LLM claim verification (no GEMINI_API_KEY configured)."],
        )

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=30000),
    )
    prompt = f"""You are a strict fact-checker for an AI news Reel.
Compare the NARRATION and CLAIMS_MADE strictly against the VERIFIED_SOURCE_TEXT.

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
- Flag any specific statistic, benchmark, pricing number, availability claim, or feature mentioned in the narration that is NOT supported by VERIFIED_SOURCE_TEXT.
- General beginner explanations of widely known concepts (like "AI agents can help automate tasks") are fine as long as they don't misattribute unsupported capabilities to the product.
- Set passed=true ONLY if there are zero unsupported or invented factual claims.
"""
    for model_name in (verifier_model, fallback_model):
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.0,
                    response_mime_type="application/json",
                    response_json_schema=ClaimCheckResult.model_json_schema(),
                ),
            )
            return ClaimCheckResult.model_validate_json(resp.text)
        except Exception:
            continue

    return ClaimCheckResult(
        passed=False,
        unsupported_claims=["Claim verification call failed; requires manual check."],
    )


def validate_script(
    payload: GeneratedScriptPayload,
    source_text: str,
    api_key: str = "",
    verifier_model: str = "gemini-3.5-flash-lite",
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

    # Validate dual-script pure Devanagari phonetic beats whenever present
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
