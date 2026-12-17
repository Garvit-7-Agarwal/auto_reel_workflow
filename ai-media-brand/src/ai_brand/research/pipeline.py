"""End-to-end Phase 2 orchestrator: discover -> verify -> dedup -> score -> store."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import httpx

from ai_brand.config import Settings
from ai_brand.db import Database
from ai_brand.models import DiscoveryRunSummary, TopicStatus, VerifiedTopic
from ai_brand.research.scorer import compute_topic_key, is_duplicate_title, score_topic
from ai_brand.research.sources import USER_AGENT, discover_all_candidates
from ai_brand.research.verifier import canonicalize_url, verify_candidate


def run_discovery_pipeline(
    settings: Settings,
    db: Database,
    check_remote_urls: bool = True,
    select_top: bool = True,
) -> tuple[DiscoveryRunSummary, list[VerifiedTopic]]:
    """Discover, verify, deduplicate, score, and queue top daily AI topics."""
    started_at = datetime.now(timezone.utc)
    run_id = uuid.uuid4().hex[:12]

    candidates, queried, succeeded, errors = discover_all_candidates(
        timeout_seconds=settings.http_timeout_seconds,
        github_token=settings.github_token,
    )

    known_keys, known_titles = db.get_known_keys_and_titles()
    duplicates_skipped = 0
    rejected_count = 0
    queued_topics: list[VerifiedTopic] = []

    with httpx.Client(
        timeout=settings.http_timeout_seconds,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        for cand in candidates:
            pre_key = compute_topic_key(canonicalize_url(cand.url))
            if pre_key in known_keys or is_duplicate_title(cand.title, known_titles):
                duplicates_skipped += 1
                continue

            verification = verify_candidate(
                cand,
                max_age_days=settings.max_topic_age_days,
                client=client if check_remote_urls else None,
                check_remote_url=check_remote_urls,
            )
            topic_key = compute_topic_key(verification.canonical_url)
            if topic_key in known_keys:
                duplicates_skipped += 1
                continue

            scores, suggested_format = score_topic(cand, verification)
            total = scores.total

            if verification.rejection_reason is not None:
                status = TopicStatus.REJECTED
                rejected_count += 1
            elif total < settings.min_quality_score:
                verification.rejection_reason = (
                    f"below_min_quality_score ({total} < {settings.min_quality_score})"
                )
                status = TopicStatus.REJECTED
                rejected_count += 1
            else:
                status = TopicStatus.QUEUED

            topic = VerifiedTopic(
                topic_key=topic_key,
                source_id=cand.source_id,
                source_name=cand.source_name,
                category=cand.category,
                title=cand.title,
                url=cand.url,
                canonical_url=verification.canonical_url,
                published_at=cand.published_at,
                summary=cand.summary,
                verification=verification,
                scores=scores,
                total_score=total,
                status=status,
                suggested_format=suggested_format,
                discovered_at=datetime.now(timezone.utc),
            )
            db.upsert_topic(topic)
            known_keys.add(topic_key)
            known_titles.append(cand.title)
            if status == TopicStatus.QUEUED:
                queued_topics.append(topic)

    selected: list[VerifiedTopic] = []
    if select_top:
        selected = db.select_top_candidates(limit=settings.daily_video_target)

    finished_at = datetime.now(timezone.utc)
    summary = DiscoveryRunSummary(
        run_id=run_id,
        started_at=started_at,
        finished_at=finished_at,
        sources_queried=queried,
        sources_succeeded=succeeded,
        raw_fetched=len(candidates),
        duplicates_skipped=duplicates_skipped,
        rejected_count=rejected_count,
        queued_count=len(queued_topics),
        selected_count=len(selected),
        errors=errors,
    )
    db.record_run(summary)
    return summary, selected
