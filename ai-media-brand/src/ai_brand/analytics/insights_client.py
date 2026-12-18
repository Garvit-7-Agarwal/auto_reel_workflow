"""Fetches official Instagram Reels Insights via the Meta Graph API."""

from __future__ import annotations

from datetime import datetime, timezone

from ai_brand.config import Settings
from ai_brand.db import Database
from ai_brand.models import MediaInsightRecord, PublicationStatus
from ai_brand.publishing.meta_client import MetaAPIError, MetaGraphClient

SUPPORTED_REEL_METRICS = (
    "views",
    "reach",
    "likes",
    "comments",
    "shares",
    "saved",
    "total_interactions",
    "ig_reels_avg_watch_time",
)


def determine_window_label(published_at: datetime, now_utc: datetime | None = None) -> str:
    """Assign snapshot bucket (2h, 24h, 72h, 7d) based on Reel age."""
    ref = now_utc or datetime.now(timezone.utc)
    pub = published_at if published_at.tzinfo else published_at.replace(tzinfo=timezone.utc)
    hours = (ref - pub).total_seconds() / 3600.0
    if hours < 12:
        return "2h"
    if hours < 48:
        return "24h"
    if hours < 120:
        return "72h"
    return "7d"


def fetch_media_insights(
    client: MetaGraphClient,
    topic_key: str,
    ig_media_id: str,
    window_label: str,
) -> MediaInsightRecord:
    """Query official Meta Insights and map only metrics actually returned by the API."""
    payload = client._request(
        "GET",
        f"/{ig_media_id}/insights",
        params={"metric": ",".join(SUPPORTED_REEL_METRICS)},
    )
    values_map: dict[str, float] = {}
    for entry in payload.get("data", []):
        name = str(entry.get("name", ""))
        vals = entry.get("values") or []
        if vals and isinstance(vals[0], dict) and "value" in vals[0]:
            try:
                values_map[name] = float(vals[0]["value"])
            except Exception:
                pass

    watch_time_raw = values_map.get("ig_reels_avg_watch_time")
    return MediaInsightRecord(
        topic_key=topic_key,
        ig_media_id=ig_media_id,
        window_label=window_label,
        plays=int(values_map.get("views", values_map.get("plays", 0))),
        reach=int(values_map.get("reach", 0)),
        likes=int(values_map.get("likes", 0)),
        comments=int(values_map.get("comments", 0)),
        shares=int(values_map.get("shares", 0)),
        saved=int(values_map.get("saved", 0)),
        total_interactions=int(values_map.get("total_interactions", 0)),
        avg_watch_time_sec=round(watch_time_raw / 1000.0, 2) if watch_time_raw else None,
        collected_at=datetime.now(timezone.utc),
    )


def collect_insights_for_published(
    settings: Settings,
    db: Database,
    meta_client: MetaGraphClient | None = None,
) -> list[MediaInsightRecord]:
    """Pull latest Insights snapshots for all published Reels."""
    pubs = [
        p
        for p in db.list_publications(limit=100)
        if p.status == PublicationStatus.PUBLISHED and p.ig_media_id
    ]
    if not pubs:
        return []

    client = meta_client or MetaGraphClient(
        access_token=settings.meta_access_token,
        ig_user_id=settings.meta_ig_user_id,
        api_version=settings.meta_graph_api_version,
    )
    collected: list[MediaInsightRecord] = []
    for pub in pubs:
        window = determine_window_label(pub.published_at or pub.updated_at)
        try:
            rec = fetch_media_insights(client, pub.topic_key, pub.ig_media_id, window)
            db.save_insight(rec)
            collected.append(rec)
        except MetaAPIError as exc:
            db.add_log("analytics", f"Insights failed for {pub.ig_media_id}: {exc}", level="WARNING")
    return collected
