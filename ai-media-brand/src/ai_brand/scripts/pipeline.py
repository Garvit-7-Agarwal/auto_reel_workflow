"""End-to-end Phase 3 pipeline: read source -> generate script -> verify claims -> save."""

from __future__ import annotations

from datetime import datetime, timezone

from ai_brand.config import Settings
from ai_brand.db import Database
from ai_brand.models import VerifiedTopic, VideoScriptRecord
from ai_brand.scripts.generator import generate_script_with_gemini
from ai_brand.scripts.source_reader import fetch_source_context
from ai_brand.scripts.validator import validate_script


def generate_script_for_topic(
    settings: Settings,
    db: Database,
    topic: VerifiedTopic,
) -> VideoScriptRecord:
    """Fetch source text, generate script + storyboard, validate claims, and persist."""
    source_text = fetch_source_context(
        url=topic.canonical_url,
        fallback_summary=topic.summary,
        timeout_seconds=settings.http_timeout_seconds,
    )
    payload, model_used = generate_script_with_gemini(
        api_key=settings.gemini_api_key,
        topic=topic,
        source_text=source_text,
        primary_model=settings.gemini_model or settings.gemini_script_model,
    )
    validation = validate_script(
        payload=payload,
        source_text=source_text,
        api_key=settings.gemini_api_key,
        verifier_model=settings.gemini_model or settings.gemini_verifier_model,
        run_llm_claim_check=True,
    )

    # One automatic repair pass if claim check flagged unsupported statements
    if not validation.claim_check.passed and validation.claim_check.unsupported_claims:
        repair_context = (
            source_text
            + "\n\nIMPORTANT CORRECTION: Do NOT claim any of the following unsupported items: "
            + "; ".join(validation.claim_check.unsupported_claims)
        )
        payload, model_used = generate_script_with_gemini(
            api_key=settings.gemini_api_key,
            topic=topic,
            source_text=repair_context,
            primary_model=settings.gemini_model or settings.gemini_script_model,
        )
        validation = validate_script(
            payload=payload,
            source_text=source_text,
            api_key=settings.gemini_api_key,
            verifier_model=settings.gemini_model or settings.gemini_verifier_model,
            run_llm_claim_check=True,
        )

    now = datetime.now(timezone.utc)
    record = VideoScriptRecord(
        topic_key=topic.topic_key,
        payload=payload,
        validation=validation,
        source_excerpt=source_text[:2500],
        model_used=model_used,
        created_at=now,
        updated_at=now,
    )
    db.save_script(record)
    return record


def run_script_generation_batch(
    settings: Settings,
    db: Database,
    limit: int | None = None,
) -> list[VideoScriptRecord]:
    """Generate and verify scripts for up to `limit` SELECTED topics."""
    target = limit if limit is not None else settings.daily_video_target
    topics = db.get_selected_topics_needing_scripts(limit=target)
    records: list[VideoScriptRecord] = []
    for topic in topics:
        records.append(generate_script_for_topic(settings, db, topic))
    return records
