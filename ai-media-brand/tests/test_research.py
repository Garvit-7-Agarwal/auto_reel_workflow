"""Unit tests for Phase 2 research, verification, deduplication, and scoring."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from ai_brand.db import Database
from ai_brand.models import (
    SourceCategory,
    TopicCandidate,
    TopicStatus,
    VerifiedTopic,
)
from ai_brand.research.scorer import compute_topic_key, is_duplicate_title, score_topic
from ai_brand.research.verifier import canonicalize_url, verify_candidate


def test_canonicalize_url_strips_tracking() -> None:
    url = "https://blog.google/technology/ai/new-model/?utm_source=rss&utm_medium=feed#top"
    assert canonicalize_url(url) == "https://blog.google/technology/ai/new-model"


def test_verify_rejects_clickbait_and_stale() -> None:
    stale = TopicCandidate(
        source_id="openai_news",
        source_name="OpenAI News",
        category=SourceCategory.AI_LAB,
        title="Old AI release",
        url="https://openai.com/news/old",
        published_at=datetime.now(timezone.utc) - timedelta(days=30),
        summary="Released last month.",
    )
    res_stale = verify_candidate(stale, max_age_days=14, check_remote_url=False)
    assert res_stale.rejection_reason is not None
    assert "stale_topic" in res_stale.rejection_reason

    bait = TopicCandidate(
        source_id="techcrunch_ai",
        source_name="TechCrunch AI",
        category=SourceCategory.TOOLS_NEWS,
        title="You won't believe this shocking AI secret trick",
        url="https://example.com/bait",
        published_at=datetime.now(timezone.utc),
        summary="Clickbait post",
    )
    res_bait = verify_candidate(bait, max_age_days=14, check_remote_url=False)
    assert res_bait.rejection_reason == "clickbait_language_detected"

    unsafe = TopicCandidate(
        source_id="huggingface_trending_spaces",
        source_name="Hugging Face Trending Spaces",
        category=SourceCategory.OPEN_SOURCE,
        title="Free AI Demo Space: nsfw adult generator",
        url="https://huggingface.co/spaces/example/nsfw-demo",
        published_at=datetime.now(timezone.utc),
        summary="Unsafe adult demo",
    )
    res_unsafe = verify_candidate(unsafe, max_age_days=14, check_remote_url=False)
    assert res_unsafe.rejection_reason == "brand_safety_or_low_value_filter"


def test_dedup_and_scoring_favor_free_india_and_demos() -> None:
    assert is_duplicate_title(
        "Google Launches Antigravity AI IDE for Developers",
        ["Google launches new Antigravity AI IDE for developers today"],
    )
    cand = TopicCandidate(
        source_id="huggingface_trending_spaces",
        source_name="Hugging Face Trending Spaces",
        category=SourceCategory.OPEN_SOURCE,
        title="Free AI Demo Space: Sarvam Indic Voice Agent for India",
        url="https://huggingface.co/spaces/sarvam/demo",
        published_at=datetime.now(timezone.utc) - timedelta(hours=10),
        summary="Open source free tier demo app for Indian developers to build voice agents.",
        raw_metadata={"likes": 320},
    )
    ver = verify_candidate(cand, check_remote_url=False)
    assert ver.rejection_reason is None
    assert ver.pricing_tier == "free_open_source"
    scores, fmt = score_topic(cand, ver)
    assert scores.total >= 80.0
    assert fmt == "screen_demo_plus_motion"


def test_sqlite_persistence_and_selection(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    cand = TopicCandidate(
        source_id="google_ai_blog",
        source_name="Google AI Blog",
        category=SourceCategory.AI_LAB,
        title="Introducing Gemini Free Tier Updates",
        url="https://blog.google/technology/ai/gemini-free-tier/",
        published_at=datetime.now(timezone.utc),
        summary="Free tier developer API update with coding demo.",
    )
    ver = verify_candidate(cand, check_remote_url=False)
    scores, fmt = score_topic(cand, ver)
    topic = VerifiedTopic(
        topic_key=compute_topic_key(ver.canonical_url),
        source_id=cand.source_id,
        source_name=cand.source_name,
        category=cand.category,
        title=cand.title,
        url=cand.url,
        canonical_url=ver.canonical_url,
        published_at=cand.published_at,
        summary=cand.summary,
        verification=ver,
        scores=scores,
        total_score=scores.total,
        status=TopicStatus.QUEUED,
        suggested_format=fmt,
        discovered_at=datetime.now(timezone.utc),
    )
    db.upsert_topic(topic)
    selected = db.select_top_candidates(limit=5)
    assert len(selected) == 1
    assert selected[0].status == TopicStatus.SELECTED
