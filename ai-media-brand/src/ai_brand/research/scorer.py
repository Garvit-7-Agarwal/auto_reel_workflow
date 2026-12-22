"""Topic deduplication and 6-factor scoring engine."""

from __future__ import annotations

import hashlib
import re

from ai_brand.models import (
    ScoreBreakdown,
    SourceCategory,
    TopicCandidate,
    VerificationResult,
)

STOPWORDS = {
    "a", "an", "the", "and", "or", "for", "of", "to", "in", "on", "with",
    "how", "why", "what", "is", "are", "new", "ai", "model", "tool", "free",
}


def compute_topic_key(canonical_url: str) -> str:
    """Deterministic primary key from canonicalized URL."""
    return hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()[:20]


def _tokenize_title(title: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", title.lower())
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def is_duplicate_title(
    title: str,
    existing_titles: list[str],
    threshold: float = 0.62,
) -> bool:
    """Detect near-duplicate stories across different outlets via Jaccard similarity."""
    tokens_a = _tokenize_title(title)
    if len(tokens_a) < 2:
        return False
    for other in existing_titles:
        tokens_b = _tokenize_title(other)
        if not tokens_b:
            continue
        union = tokens_a | tokens_b
        if not union:
            continue
        jaccard = len(tokens_a & tokens_b) / len(union)
        if jaccard >= threshold:
            return True
    return False


def score_topic(
    candidate: TopicCandidate,
    verification: VerificationResult,
) -> tuple[ScoreBreakdown, str]:
    """Compute transparent 0-100 score and pick topic-appropriate video format."""
    text_blob = f"{candidate.title} {candidate.summary}".lower()
    meta = candidate.raw_metadata

    # 1. Current relevance (0..20)
    is_placement_cat = candidate.category in (
        SourceCategory.DSA_CODING,
        SourceCategory.AI_ML,
        SourceCategory.SYSTEM_DESIGN,
        SourceCategory.SOFTWARE_DEV,
        SourceCategory.CS_FUNDAMENTALS,
        SourceCategory.PLACEMENT_PREP,
    )
    if candidate.raw_metadata.get("evergreen") and is_placement_cat:
        relevance = 18.0
    elif verification.age_days is None:
        relevance = 12.0
    elif verification.age_days <= 2.0:
        relevance = 20.0
    elif verification.age_days <= 5.0:
        relevance = 17.0
    elif verification.age_days <= 10.0:
        relevance = 13.0
    else:
        relevance = 9.0

    # 2. Audience usefulness (0..20)
    usefulness = 10.0
    if verification.pricing_tier in ("free_open_source", "free_tier_available"):
        usefulness += 5.0
    if is_placement_cat:
        usefulness += 6.0
    if any(k in text_blob for k in ("tutorial", "guide", "workflow", "api", "agent", "cli", "demo", "build", "interview", "explained", "vs")):
        usefulness += 5.0
    usefulness = min(usefulness, 20.0)

    # 3. Trending potential (0..15)
    trending = 7.0
    stars = int(meta.get("stars", 0) or 0)
    upvotes = int(meta.get("upvotes", 0) or 0)
    likes = int(meta.get("likes", 0) or 0)
    if stars >= 2000 or upvotes >= 40 or likes >= 200:
        trending = 15.0
    elif stars >= 500 or upvotes >= 15 or likes >= 50:
        trending = 12.0
    elif candidate.category in (SourceCategory.AI_LAB, SourceCategory.SYSTEM_DESIGN, SourceCategory.DSA_CODING):
        trending = 13.0
    elif is_placement_cat:
        trending = 12.0

    # 4. Novelty (0..15)
    novelty = 9.0
    if any(k in text_blob for k in ("introducing", "launch", "release", "announcing", "open-source", "v2", "v3", "v4", "vs", "why")):
        novelty += 5.0
    if candidate.category == SourceCategory.AI_LAB:
        novelty = min(novelty + 1.0, 15.0)
    novelty = min(novelty, 15.0)

    # 5. India relevance (0..15) — Indian IT placement aspirants strongly benefit from DSA/SD/CS/Placement prep
    india_score = 4.0
    if candidate.category == SourceCategory.INDIA_AI or "direct india relevance" in verification.india_relevance_note.lower():
        india_score = 15.0
    elif is_placement_cat:
        india_score = 13.0
    elif verification.pricing_tier in ("free_open_source", "free_tier_available"):
        india_score = 10.0

    # 6. Visual demo potential (0..15)
    if candidate.source_id == "huggingface_trending_spaces" or any(
        k in text_blob for k in ("demo", "ui", "website", "app", "video", "image", "coding", "ide", "robotics")
    ):
        visual = 14.0
        suggested_format = "screen_demo_plus_motion"
    elif candidate.category in (SourceCategory.SYSTEM_DESIGN, SourceCategory.CS_FUNDAMENTALS):
        visual = 14.0
        suggested_format = "animated_diagram_storytelling"
    elif candidate.category in (SourceCategory.OPEN_SOURCE, SourceCategory.DSA_CODING, SourceCategory.SOFTWARE_DEV):
        visual = 13.0
        suggested_format = "code_walkthrough_and_diagram"
    elif candidate.category == SourceCategory.RESEARCH:
        visual = 10.0
        suggested_format = "animated_diagram_storytelling"
    else:
        visual = 11.0
        suggested_format = "news_explainer_with_motion"

    breakdown = ScoreBreakdown(
        current_relevance=relevance,
        audience_usefulness=usefulness,
        trending_potential=trending,
        novelty=novelty,
        india_relevance=india_score,
        visual_demo_potential=visual,
    )
    return breakdown, suggested_format
