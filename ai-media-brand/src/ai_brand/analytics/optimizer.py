"""Analyzes collected Reel Insights to surface winning topics, styles, and IST slots."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ai_brand.db import Database
from ai_brand.publishing.scheduler import IST


def compute_strategy_summary(db: Database) -> dict[str, Any]:
    """Aggregate performance by category, visual style, duration bucket, and IST hour."""
    insights = db.list_insights(limit=200)
    if not insights:
        return {
            "has_data": False,
            "total_snapshots": 0,
            "summary": "No live Instagram Insights collected yet. Publish Reels with Meta API connected to populate analytics.",
            "by_category": [],
            "by_style": [],
            "by_duration_bucket": [],
            "by_ist_hour": [],
            "top_reels": [],
        }

    # Keep latest snapshot per topic_key
    latest_by_topic = {}
    for row in insights:
        prev = latest_by_topic.get(row.topic_key)
        if prev is None or row.collected_at > prev.collected_at:
            latest_by_topic[row.topic_key] = row

    cat_stats: dict[str, list[int]] = defaultdict(list)
    style_stats: dict[str, list[int]] = defaultdict(list)
    dur_stats: dict[str, list[int]] = defaultdict(list)
    hour_stats: dict[str, list[int]] = defaultdict(list)
    top_reels: list[dict[str, Any]] = []

    topics_by_key = {t.topic_key: t for t in db.list_topics(limit=200)}
    videos_by_key = {v.topic_key: v for v in db.list_videos(limit=200)}
    pubs_by_key = {p.topic_key: p for p in db.list_publications(limit=200)}

    total_plays = 0
    total_reach = 0
    total_likes = 0
    total_comments = 0
    total_shares = 0
    total_saved = 0
    watch_times: list[float] = []

    for key, ins in latest_by_topic.items():
        topic = topics_by_key.get(key) or db.get_topic(key)
        video = videos_by_key.get(key) or db.get_video(key)
        pub = pubs_by_key.get(key) or db.get_publication(key)

        total_plays += ins.plays
        total_reach += ins.reach
        total_likes += ins.likes
        total_comments += ins.comments
        total_shares += ins.shares
        total_saved += ins.saved
        if ins.avg_watch_time_sec is not None:
            watch_times.append(ins.avg_watch_time_sec)

        score_metric = ins.plays + (ins.shares * 5) + (ins.saved * 4)
        if topic:
            cat_stats[topic.category.value].append(score_metric)
        if video:
            style_stats[video.style_direction].append(score_metric)
            bucket = "<45s" if video.duration_sec < 45 else ("45-75s" if video.duration_sec <= 75 else ">75s")
            dur_stats[bucket].append(score_metric)
        if pub and pub.published_at:
            ist_hr = pub.published_at.astimezone(IST).strftime("%H:00 IST")
            hour_stats[ist_hr].append(score_metric)

        top_reels.append(
            {
                "topic_key": key,
                "title": topic.title if topic else key,
                "plays": ins.plays,
                "reach": ins.reach,
                "likes": ins.likes,
                "comments": ins.comments,
                "shares": ins.shares,
                "saved": ins.saved,
                "avg_watch_time_sec": ins.avg_watch_time_sec,
                "style": video.style_direction if video else "",
                "duration_sec": round(video.duration_sec, 1) if video else None,
                "permalink": pub.permalink if pub else "",
                "window": ins.window_label,
            }
        )

    def _rank(d: dict[str, list[int]]) -> list[dict[str, Any]]:
        rows = [
            {
                "label": k,
                "count": len(v),
                "avg_engagement_score": round(sum(v) / len(v), 1),
            }
            for k, v in d.items()
        ]
        rows.sort(key=lambda r: r["avg_engagement_score"], reverse=True)
        return rows

    top_reels.sort(key=lambda r: r["plays"] + r["shares"] * 5 + r["saved"] * 4, reverse=True)

    return {
        "has_data": True,
        "total_snapshots": len(insights),
        "summary": f"Analyzed {len(latest_by_topic)} published Reels across {len(insights)} Insights snapshots.",
        "totals": {
            "reels_tracked": len(latest_by_topic),
            "plays": total_plays,
            "reach": total_reach,
            "likes": total_likes,
            "comments": total_comments,
            "shares": total_shares,
            "saved": total_saved,
            "avg_watch_time_sec": round(sum(watch_times) / len(watch_times), 2) if watch_times else None,
        },
        "by_category": _rank(cat_stats),
        "by_style": _rank(style_stats),
        "by_duration_bucket": _rank(dur_stats),
        "by_ist_hour": _rank(hour_stats),
        "top_reels": top_reels[:10],
    }
