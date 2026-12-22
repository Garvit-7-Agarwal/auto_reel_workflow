"""Dynamic IT Placement AI Strategy Engine & Category Prioritizer.

Computes real category-wise performance from actual Supabase/SQLite publications and
Instagram Insights (zero hardcoded winners, zero fake analytics), maintains balanced
exploration across all 6 IT placement categories, and supports manual priority overrides.
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from ai_brand.db import Database
from ai_brand.models import PublicationStatus, SourceCategory, VideoStatus

PLACEMENT_CATEGORY_META: tuple[tuple[str, str, str], ...] = (
    (SourceCategory.DSA_CODING.value, "DSA & Coding", "Arrays, Trees, Graphs, DP, Binary Search"),
    (SourceCategory.SYSTEM_DESIGN.value, "System Design", "HLD, LLD, Caching, Sharding, Distributed Systems"),
    (SourceCategory.AI_ML.value, "AI & Machine Learning", "LLMs, RAG, Agents, ML/DL Fundamentals"),
    (SourceCategory.SOFTWARE_DEV.value, "Software Development", "APIs, Backend, Databases, Git, Languages"),
    (SourceCategory.CS_FUNDAMENTALS.value, "CS Fundamentals", "DBMS, OS, Computer Networks, OOPs"),
    (SourceCategory.PLACEMENT_PREP.value, "Placement Preparation", "Interview Patterns, Verified Experiences, HR"),
)

PRIORITY_LOG_COMPONENT = "strategy_priorities"
MIN_WEIGHT = 0.5
MAX_WEIGHT = 3.0


def load_manual_priorities(db: Database) -> dict[str, float]:
    """Load latest persisted manual category weights (1.0 = neutral) from DB logs."""
    defaults = {cat_id: 1.0 for cat_id, _, _ in PLACEMENT_CATEGORY_META}
    try:
        for entry in db.list_logs(limit=300):
            if entry.component == PRIORITY_LOG_COMPONENT:
                parsed = json.loads(entry.message)
                if isinstance(parsed, dict):
                    for k in defaults:
                        if k in parsed:
                            try:
                                defaults[k] = round(max(MIN_WEIGHT, min(MAX_WEIGHT, float(parsed[k]))), 2)
                            except (TypeError, ValueError):
                                pass
                    return defaults
    except Exception:
        pass
    return defaults


def save_manual_priorities(db: Database, weights: dict[str, float]) -> dict[str, float]:
    """Persist clamped manual category weights cleanly across restarts & cloud workers."""
    current = load_manual_priorities(db)
    for k, v in weights.items():
        if k in current:
            current[k] = round(max(MIN_WEIGHT, min(MAX_WEIGHT, float(v))), 2)
    db.add_log(PRIORITY_LOG_COMPONENT, json.dumps(current))
    return current


def compute_ai_strategy(db: Database) -> dict[str, Any]:
    """Compute real category performance, dynamic priority allocation, and honest AI reasoning."""
    controls = db.get_system_controls()
    topics = db.list_topics(limit=300)
    videos = db.list_videos(limit=300)
    pubs = db.list_publications(limit=300)
    insights = db.list_insights(limit=300)
    manual_weights = load_manual_priorities(db)

    topics_by_key = {t.topic_key: t for t in topics}
    videos_by_key = {v.topic_key: v for v in videos}
    latest_insight: dict[str, Any] = {}
    for row in insights:
        prev = latest_insight.get(row.topic_key)
        if prev is None or row.collected_at > prev.collected_at:
            latest_insight[row.topic_key] = row

    # Bucket counts and real metrics per category
    cat_agg: dict[str, dict[str, Any]] = {
        cat_id: {
            "category": cat_id,
            "label": label,
            "description": desc,
            "queued_topics": 0,
            "generated_videos": 0,
            "published_reels": 0,
            "tracked_reels": 0,
            "views": 0,
            "reach": 0,
            "likes": 0,
            "comments": 0,
            "shares": 0,
            "saved": 0,
            "watch_times": [],
        }
        for cat_id, label, desc in PLACEMENT_CATEGORY_META
    }

    legacy_bucket: dict[str, Any] = {
        "category": "legacy_ai_news",
        "label": "Legacy AI News",
        "description": "Earlier published AI news & tools Reels",
        "tracked_reels": 0,
        "views": 0,
        "reach": 0,
        "likes": 0,
        "comments": 0,
        "shares": 0,
        "saved": 0,
        "watch_times": [],
    }

    for t in topics:
        b = cat_agg.get(t.category.value)
        if b is not None and t.status.value in ("queued", "selected"):
            b["queued_topics"] += 1

    for v in videos:
        t = topics_by_key.get(v.topic_key)
        if t and t.category.value in cat_agg:
            cat_agg[t.category.value]["generated_videos"] += 1

    for p in pubs:
        if p.status == PublicationStatus.PUBLISHED:
            t = topics_by_key.get(p.topic_key)
            if t and t.category.value in cat_agg:
                cat_agg[t.category.value]["published_reels"] += 1

    for key, ins in latest_insight.items():
        t = topics_by_key.get(key)
        target = cat_agg.get(t.category.value) if t else None
        if target is None:
            target = legacy_bucket
        target["tracked_reels"] += 1
        target["views"] += int(ins.plays)
        target["reach"] += int(ins.reach)
        target["likes"] += int(ins.likes)
        target["comments"] += int(ins.comments)
        target["shares"] += int(ins.shares)
        target["saved"] += int(ins.saved)
        if ins.avg_watch_time_sec is not None:
            target["watch_times"].append(float(ins.avg_watch_time_sec))

    # Build category metrics + dynamic priority score with exploration floor
    rows: list[dict[str, Any]] = []
    raw_weights: dict[str, float] = {}
    for cat_id, _, _ in PLACEMENT_CATEGORY_META:
        b = cat_agg[cat_id]
        interactions = b["likes"] + b["comments"] + b["shares"] + b["saved"]
        eng_rate = round((interactions / b["reach"]) * 100.0, 2) if b["reach"] > 0 else 0.0
        avg_watch = round(sum(b["watch_times"]) / len(b["watch_times"]), 2) if b["watch_times"] else None
        avg_views = round(b["views"] / b["tracked_reels"], 1) if b["tracked_reels"] > 0 else 0.0

        # Composite signal: real performance + exploration bonus for untested categories
        if b["tracked_reels"] > 0:
            perf_signal = min(3.0, 0.75 + (eng_rate / 4.0) + ((avg_watch or 0.0) / 10.0) + (avg_views / 400.0))
        else:
            perf_signal = 1.05  # mild exploration boost so new IT placement categories get tested

        manual_w = manual_weights.get(cat_id, 1.0)
        # Keep minimum floor so no category is completely starved
        final_w = max(0.35, perf_signal * manual_w)
        raw_weights[cat_id] = final_w

        rows.append(
            {
                "category": cat_id,
                "label": b["label"],
                "description": b["description"],
                "queued_topics": b["queued_topics"],
                "generated_videos": b["generated_videos"],
                "published_reels": b["published_reels"],
                "tracked_reels": b["tracked_reels"],
                "views": b["views"],
                "reach": b["reach"],
                "likes": b["likes"],
                "comments": b["comments"],
                "shares": b["shares"],
                "saved": b["saved"],
                "engagement_rate_pct": eng_rate,
                "avg_views": avg_views,
                "avg_watch_time_sec": avg_watch,
                "manual_weight": manual_w,
                "performance_score": round(perf_signal * 33.3, 1),
                "trend": "growing" if eng_rate >= 4.0 else ("testing" if b["tracked_reels"] == 0 else "steady"),
            }
        )

    total_w = sum(raw_weights.values()) or 1.0
    weekly_total = max(7, controls.daily_video_target * 7)
    for r in rows:
        share = raw_weights[r["category"]] / total_w
        r["recommended_share_pct"] = round(share * 100.0, 1)
        r["recommended_weekly_videos"] = max(1, int(round(share * weekly_total)))

    rows.sort(key=lambda r: (r["recommended_share_pct"], r["avg_views"]), reverse=True)
    leader = rows[0] if rows else None

    # Build honest, data-grounded AI reasoning
    tracked_placement = sum(r["tracked_reels"] for r in rows)
    reasons: list[str] = []
    if tracked_placement == 0:
        reasons.append(
            f"Balanced exploration mode active across all 6 IT placement categories. "
            f"{legacy_bucket['tracked_reels']} earlier AI-news Reels are tracked in Insights "
            f"({legacy_bucket['views']} views total); new placement Reels will calibrate dynamic weights automatically."
        )
    else:
        reasons.append(
            f"Top priority is currently {leader['label']} ({leader['recommended_share_pct']}% share, "
            f"{leader['avg_views']} avg views, {leader['engagement_rate_pct']}% engagement rate)."
        )
        untested = [r["label"] for r in rows if r["tracked_reels"] == 0]
        if untested:
            reasons.append(
                f"Maintaining exploration slots for untested categories: {', '.join(untested)}."
            )

    # Next recommended topics from queue — STRICTLY the 6 new IT Placement categories
    allowed_cats = {cat_id for cat_id, _, _ in PLACEMENT_CATEGORY_META}
    next_topics = sorted(
        [
            t for t in topics
            if t.status.value in ("selected", "queued") and t.category.value in allowed_cats
        ],
        key=lambda t: t.total_score * manual_weights.get(t.category.value, 1.0),
        reverse=True,
    )[:8]
    next_up = [
        {
            "topic_key": t.topic_key,
            "title": t.title,
            "category": t.category.value,
            "score": round(t.total_score, 1),
            "evidence_type": t.verification.evidence_type,
            "interview_pattern": t.verification.interview_pattern,
            "status": t.status.value,
        }
        for t in next_topics
    ]

    # Top overall tracked Reels (including legacy published Reels so real stats stay visible)
    top_reels = sorted(
        [
            {
                "topic_key": key,
                "title": (topics_by_key[key].title if key in topics_by_key else key),
                "category": (topics_by_key[key].category.value if key in topics_by_key else "legacy_ai_news"),
                "views": int(ins.plays),
                "reach": int(ins.reach),
                "likes": int(ins.likes),
                "shares": int(ins.shares),
                "saved": int(ins.saved),
                "avg_watch_time_sec": ins.avg_watch_time_sec,
            }
            for key, ins in latest_insight.items()
        ],
        key=lambda x: x["views"] + x["shares"] * 5 + x["saved"] * 4,
        reverse=True,
    )[:6]

    return {
        "best_category": leader["label"] if leader else None,
        "has_placement_insights": tracked_placement > 0,
        "legacy_summary": {
            "tracked_reels": legacy_bucket["tracked_reels"],
            "views": legacy_bucket["views"],
            "reach": legacy_bucket["reach"],
            "likes": legacy_bucket["likes"],
            "shares": legacy_bucket["shares"],
            "saved": legacy_bucket["saved"],
        },
        "reasoning": reasons,
        "categories": rows,
        "manual_priorities": manual_weights,
        "recommended_next_topics": next_up,
        "top_reels": top_reels,
        "daily_target": controls.daily_video_target,
        "weekly_target": weekly_total,
    }


def build_content_calendar(db: Database) -> list[dict[str, Any]]:
    """Return unified real Content Calendar items across generated, approved, scheduled, published, failed."""
    topics_by_key = {t.topic_key: t for t in db.list_topics(limit=300)}
    videos_by_key = {v.topic_key: v for v in db.list_videos(limit=300)}
    pubs_by_key = {p.topic_key: p for p in db.list_publications(limit=300)}

    keys = list(dict.fromkeys([*pubs_by_key.keys(), *videos_by_key.keys()]))
    items: list[dict[str, Any]] = []
    for k in keys:
        t = topics_by_key.get(k)
        v = videos_by_key.get(k)
        p = pubs_by_key.get(k)
        if p:
            status = p.status.value
            date_iso = (p.published_at or p.scheduled_for_ist or p.updated_at).isoformat()
            permalink = p.permalink
            error = p.error_message
        elif v:
            status = v.status.value
            date_iso = v.updated_at.isoformat()
            permalink = ""
            error = ""
        else:
            continue

        items.append(
            {
                "topic_key": k,
                "title": t.title if t else k,
                "category": t.category.value if t else "legacy_ai_news",
                "status": status,
                "date_iso": date_iso,
                "duration_sec": round(v.duration_sec, 1) if v else None,
                "permalink": permalink,
                "error_message": error,
            }
        )

    items.sort(key=lambda x: x["date_iso"], reverse=True)
    return items[:60]
