"""Persistent SQLite storage for topics, research notes, and run logs."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row

from ai_brand.config import Settings

from ai_brand.models import (
    ActivityLogEntry,
    DiscoveryRunSummary,
    MediaInsightRecord,
    PublicationRecord,
    PublicationStatus,
    ScoreBreakdown,
    SourceCategory,
    SystemControls,
    TopicStatus,
    VerificationResult,
    VerifiedTopic,
    VideoBuildRecord,
    VideoScriptRecord,
    VideoStatus,
)


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS topics (
    topic_key TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    published_at TEXT,
    summary TEXT NOT NULL,
    verification_json TEXT NOT NULL,
    scores_json TEXT NOT NULL,
    total_score REAL NOT NULL,
    status TEXT NOT NULL,
    suggested_format TEXT NOT NULL,
    discovered_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_topics_status_score
    ON topics(status, total_score DESC);

CREATE TABLE IF NOT EXISTS discovery_runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    sources_queried INTEGER NOT NULL,
    sources_succeeded INTEGER NOT NULL,
    raw_fetched INTEGER NOT NULL,
    duplicates_skipped INTEGER NOT NULL,
    rejected_count INTEGER NOT NULL,
    queued_count INTEGER NOT NULL,
    selected_count INTEGER NOT NULL,
    errors_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scripts (
    topic_key TEXT PRIMARY KEY,
    payload_json TEXT NOT NULL,
    validation_json TEXT NOT NULL,
    source_excerpt TEXT NOT NULL,
    model_used TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(topic_key) REFERENCES topics(topic_key)
);

CREATE TABLE IF NOT EXISTS videos (
    topic_key TEXT PRIMARY KEY,
    mp4_path TEXT NOT NULL,
    style_direction TEXT NOT NULL,
    voice_name TEXT NOT NULL,
    duration_sec REAL NOT NULL,
    status TEXT NOT NULL,
    qa_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(topic_key) REFERENCES topics(topic_key)
);

CREATE TABLE IF NOT EXISTS publications (
    topic_key TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    scheduled_for_ist TEXT,
    caption TEXT NOT NULL,
    public_video_url TEXT NOT NULL,
    ig_container_id TEXT NOT NULL,
    ig_media_id TEXT NOT NULL,
    permalink TEXT NOT NULL,
    error_message TEXT NOT NULL,
    published_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(topic_key) REFERENCES topics(topic_key)
);

CREATE TABLE IF NOT EXISTS system_controls (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    paused INTEGER NOT NULL DEFAULT 0,
    daily_video_target INTEGER NOT NULL DEFAULT 3,
    auto_publish_enabled INTEGER NOT NULL DEFAULT 0,
    ist_publish_slots_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id {AUTO_ID},
    level TEXT NOT NULL,
    component TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS media_insights (
    id {AUTO_ID},
    topic_key TEXT NOT NULL,
    ig_media_id TEXT NOT NULL,
    window_label TEXT NOT NULL,
    plays INTEGER NOT NULL DEFAULT 0,
    reach INTEGER NOT NULL DEFAULT 0,
    likes INTEGER NOT NULL DEFAULT 0,
    comments INTEGER NOT NULL DEFAULT 0,
    shares INTEGER NOT NULL DEFAULT 0,
    saved INTEGER NOT NULL DEFAULT 0,
    total_interactions INTEGER NOT NULL DEFAULT 0,
    avg_watch_time_sec REAL,
    collected_at TEXT NOT NULL,
    UNIQUE(topic_key, window_label)
);
"""


class _ConnProxy:
    """Normalizes SQLite (`?`) and PostgreSQL (`%s`) parameter execution."""

    def __init__(self, raw_conn: Any, is_postgres: bool) -> None:
        self._conn = raw_conn
        self._is_pg = is_postgres

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        q = sql.replace("?", "%s") if self._is_pg else sql
        return self._conn.execute(q, params)

    def executescript(self, script: str) -> None:
        if not self._is_pg:
            self._conn.executescript(script)
            return
        for stmt in script.split(";"):
            s = stmt.strip()
            if s:
                self._conn.execute(s)


_INITIALIZED_SCHEMAS: set[str] = set()
_SCHEMA_LOCK = threading.Lock()


class Database:
    """Dual-backend persistent store (SQLite locally, PostgreSQL in cloud)."""

    def __init__(self, db_target: Path | str) -> None:
        self._local = threading.local()
        if isinstance(db_target, str):
            db_target = db_target.strip()
        if isinstance(db_target, str) and db_target.startswith(("postgresql://", "postgres://")):
            self.is_postgres = True
            self.database_url = db_target
            self.db_path = Path("postgres")
        else:
            self.is_postgres = False
            raw = str(db_target)
            if raw.startswith("sqlite:///"):
                raw = raw[len("sqlite:///") :]
            self.db_path = Path(raw)
            self.database_url = f"sqlite:///{self.db_path}"
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @classmethod
    def from_settings(cls, settings: Settings) -> "Database":
        if settings.is_postgres:
            return cls(settings.database_url)
        return cls(settings.sqlite_path)

    def _get_pg_conn(self) -> Any:
        conn = getattr(self._local, "pg_conn", None)
        last_used = getattr(self._local, "pg_last_used", 0.0)
        if conn is not None:
            if getattr(conn, "closed", False) or getattr(conn, "broken", False):
                conn = None
            elif time.monotonic() - last_used > 45.0:
                try:
                    conn.execute("SELECT 1")
                    conn.commit()
                except Exception:
                    try:
                        conn.close()
                    except Exception:
                        pass
                    conn = None
        if conn is None:
            conn = psycopg.connect(self.database_url, row_factory=dict_row)
            self._local.pg_conn = conn
        return conn

    @contextmanager
    def _conn(self) -> Iterator[_ConnProxy]:
        if self.is_postgres:
            conn = self._get_pg_conn()
            proxy = _ConnProxy(conn, is_postgres=True)
            try:
                yield proxy
                conn.commit()
                self._local.pg_last_used = time.monotonic()
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    try:
                        conn.close()
                    except Exception:
                        pass
                    self._local.pg_conn = None
                raise
        else:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            proxy = _ConnProxy(conn, is_postgres=False)
            try:
                yield proxy
                conn.commit()
            finally:
                conn.close()

    def _init_schema(self) -> None:
        if self.is_postgres and self.database_url in _INITIALIZED_SCHEMAS:
            return
        with _SCHEMA_LOCK:
            if self.is_postgres and self.database_url in _INITIALIZED_SCHEMAS:
                return
            auto_id = "SERIAL PRIMARY KEY" if self.is_postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
            ddl = SCHEMA_SQL.replace("{AUTO_ID}", auto_id)
            with self._conn() as conn:
                conn.executescript(ddl)
            if self.is_postgres:
                _INITIALIZED_SCHEMAS.add(self.database_url)

    def get_known_keys_and_titles(self) -> tuple[set[str], list[str]]:
        """Return existing topic keys and normalized titles for deduplication."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT topic_key, title FROM topics"
            ).fetchall()
        keys = {row["topic_key"] for row in rows}
        titles = [row["title"] for row in rows]
        return keys, titles

    def upsert_topic(self, topic: VerifiedTopic) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO topics (
                    topic_key, source_id, source_name, category, title, url,
                    canonical_url, published_at, summary, verification_json,
                    scores_json, total_score, status, suggested_format,
                    discovered_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_key) DO UPDATE SET
                    total_score = excluded.total_score,
                    scores_json = excluded.scores_json,
                    verification_json = excluded.verification_json,
                    updated_at = excluded.updated_at
                """,
                (
                    topic.topic_key,
                    topic.source_id,
                    topic.source_name,
                    topic.category.value,
                    topic.title,
                    topic.url,
                    topic.canonical_url,
                    topic.published_at.isoformat() if topic.published_at else None,
                    topic.summary,
                    topic.verification.model_dump_json(),
                    topic.scores.model_dump_json(),
                    topic.total_score,
                    topic.status.value,
                    topic.suggested_format,
                    topic.discovered_at.isoformat(),
                    now,
                ),
            )

    def select_top_candidates(
        self,
        limit: int,
        max_per_source: int = 2,
    ) -> list[VerifiedTopic]:
        """Promote top queued topics up to `limit` with source diversity."""
        if limit <= 0:
            return []
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT * FROM topics
                WHERE status = ?
                ORDER BY total_score DESC, discovered_at DESC
                LIMIT ?
                """,
                (TopicStatus.QUEUED.value, limit * 10),
            ).fetchall()
            candidates = [self._row_to_topic(r) for r in rows]
            selected: list[VerifiedTopic] = []
            source_counts: dict[str, int] = {}
            for item in candidates:
                if source_counts.get(item.source_id, 0) >= max_per_source:
                    continue
                selected.append(item)
                source_counts[item.source_id] = source_counts.get(item.source_id, 0) + 1
                if len(selected) >= limit:
                    break

            now = datetime.now(timezone.utc).isoformat()
            for item in selected:
                conn.execute(
                    "UPDATE topics SET status = ?, updated_at = ? WHERE topic_key = ?",
                    (TopicStatus.SELECTED.value, now, item.topic_key),
                )
                item.status = TopicStatus.SELECTED
        return selected

    def list_topics(
        self,
        status: TopicStatus | None = None,
        limit: int = 20,
    ) -> list[VerifiedTopic]:
        with self._conn() as conn:
            if status is not None:
                rows = conn.execute(
                    """
                    SELECT * FROM topics
                    WHERE status = ?
                    ORDER BY total_score DESC, discovered_at DESC
                    LIMIT ?
                    """,
                    (status.value, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM topics
                    ORDER BY total_score DESC, discovered_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [self._row_to_topic(r) for r in rows]

    def record_run(self, summary: DiscoveryRunSummary) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO discovery_runs (
                    run_id, started_at, finished_at, sources_queried,
                    sources_succeeded, raw_fetched, duplicates_skipped,
                    rejected_count, queued_count, selected_count, errors_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    summary.run_id,
                    summary.started_at.isoformat(),
                    summary.finished_at.isoformat(),
                    summary.sources_queried,
                    summary.sources_succeeded,
                    summary.raw_fetched,
                    summary.duplicates_skipped,
                    summary.rejected_count,
                    summary.queued_count,
                    summary.selected_count,
                    json.dumps(summary.errors),
                ),
            )

    def get_counts_by_status(self) -> dict[str, int]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM topics GROUP BY status"
            ).fetchall()
        return {row["status"]: int(row["cnt"]) for row in rows}

    def get_selected_topics_needing_scripts(self, limit: int = 5) -> list[VerifiedTopic]:
        """Return SELECTED topics that do not yet have a stored script."""
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT t.* FROM topics t
                LEFT JOIN scripts s ON t.topic_key = s.topic_key
                WHERE t.status = ? AND s.topic_key IS NULL
                ORDER BY t.total_score DESC, t.discovered_at DESC
                LIMIT ?
                """,
                (TopicStatus.SELECTED.value, limit),
            ).fetchall()
        return [self._row_to_topic(r) for r in rows]

    def save_script(self, record: VideoScriptRecord) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO scripts (
                    topic_key, payload_json, validation_json,
                    source_excerpt, model_used, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_key) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    validation_json = excluded.validation_json,
                    source_excerpt = excluded.source_excerpt,
                    model_used = excluded.model_used,
                    updated_at = excluded.updated_at
                """,
                (
                    record.topic_key,
                    record.payload.model_dump_json(),
                    record.validation.model_dump_json(),
                    record.source_excerpt,
                    record.model_used,
                    record.created_at.isoformat(),
                    record.updated_at.isoformat(),
                ),
            )

    def get_script(self, topic_key: str) -> VideoScriptRecord | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM scripts WHERE topic_key = ?", (topic_key,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_script(row)

    def list_scripts(self, limit: int = 20) -> list[VideoScriptRecord]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM scripts ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_script(r) for r in rows]

    def get_topic(self, topic_key: str) -> VerifiedTopic | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM topics WHERE topic_key = ?", (topic_key,)
            ).fetchone()
        return self._row_to_topic(row) if row else None

    def save_video(self, record: VideoBuildRecord) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO videos (
                    topic_key, mp4_path, style_direction, voice_name,
                    duration_sec, status, qa_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_key) DO UPDATE SET
                    mp4_path = excluded.mp4_path,
                    style_direction = excluded.style_direction,
                    voice_name = excluded.voice_name,
                    duration_sec = excluded.duration_sec,
                    status = excluded.status,
                    qa_json = excluded.qa_json,
                    updated_at = excluded.updated_at
                """,
                (
                    record.topic_key,
                    record.mp4_path,
                    record.style_direction,
                    record.voice_name,
                    record.duration_sec,
                    record.status.value,
                    record.qa_json,
                    record.created_at.isoformat(),
                    record.updated_at.isoformat(),
                ),
            )

    def get_video(self, topic_key: str) -> VideoBuildRecord | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM videos WHERE topic_key = ?", (topic_key,)
            ).fetchone()
        return self._row_to_video(row) if row else None

    def list_videos(self, limit: int = 20) -> list[VideoBuildRecord]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM videos ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._row_to_video(r) for r in rows]

    def update_video_status(self, topic_key: str, status: VideoStatus) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE videos SET status = ?, updated_at = ? WHERE topic_key = ?",
                (status.value, now, topic_key),
            )
        return cur.rowcount > 0

    def delete_video(self, topic_key: str) -> bool:
        """Remove an unpublished/failed video row so a script can be re-rendered."""
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM videos WHERE topic_key = ? AND status != ?",
                (topic_key, VideoStatus.PUBLISHED.value),
            )
        return cur.rowcount > 0

    def save_publication(self, record: PublicationRecord) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO publications (
                    topic_key, status, scheduled_for_ist, caption, public_video_url,
                    ig_container_id, ig_media_id, permalink, error_message,
                    published_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_key) DO UPDATE SET
                    status = excluded.status,
                    scheduled_for_ist = excluded.scheduled_for_ist,
                    caption = excluded.caption,
                    public_video_url = excluded.public_video_url,
                    ig_container_id = excluded.ig_container_id,
                    ig_media_id = excluded.ig_media_id,
                    permalink = excluded.permalink,
                    error_message = excluded.error_message,
                    published_at = excluded.published_at,
                    updated_at = excluded.updated_at
                """,
                (
                    record.topic_key,
                    record.status.value,
                    record.scheduled_for_ist.isoformat() if record.scheduled_for_ist else None,
                    record.caption,
                    record.public_video_url,
                    record.ig_container_id,
                    record.ig_media_id,
                    record.permalink,
                    record.error_message,
                    record.published_at.isoformat() if record.published_at else None,
                    record.created_at.isoformat(),
                    record.updated_at.isoformat(),
                ),
            )

    def get_publication(self, topic_key: str) -> PublicationRecord | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM publications WHERE topic_key = ?", (topic_key,)
            ).fetchone()
        return self._row_to_publication(row) if row else None

    def list_publications(self, limit: int = 30) -> list[PublicationRecord]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM publications ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._row_to_publication(r) for r in rows]

    def count_published_on_ist_date(self, date_prefix: str) -> int:
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM publications
                WHERE status = ? AND published_at LIKE ?
                """,
                (PublicationStatus.PUBLISHED.value, f"{date_prefix}%"),
            ).fetchone()
        return int(row["cnt"]) if row else 0

    @staticmethod
    def _row_to_publication(row: sqlite3.Row) -> PublicationRecord:
        return PublicationRecord(
            topic_key=row["topic_key"],
            status=PublicationStatus(row["status"]),
            scheduled_for_ist=(
                datetime.fromisoformat(row["scheduled_for_ist"])
                if row["scheduled_for_ist"]
                else None
            ),
            caption=row["caption"],
            public_video_url=row["public_video_url"],
            ig_container_id=row["ig_container_id"],
            ig_media_id=row["ig_media_id"],
            permalink=row["permalink"],
            error_message=row["error_message"],
            published_at=(
                datetime.fromisoformat(row["published_at"])
                if row["published_at"]
                else None
            ),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_system_controls(self) -> SystemControls:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM system_controls WHERE id = 1").fetchone()
        if row is None:
            now = datetime.now(timezone.utc)
            ctrl = SystemControls(updated_at=now)
            self.save_system_controls(ctrl)
            return ctrl
        return SystemControls(
            paused=bool(row["paused"]),
            daily_video_target=int(row["daily_video_target"]),
            auto_publish_enabled=bool(row["auto_publish_enabled"]),
            ist_publish_slots=json.loads(row["ist_publish_slots_json"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def save_system_controls(self, ctrl: SystemControls) -> None:
        now = datetime.now(timezone.utc)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO system_controls (
                    id, paused, daily_video_target, auto_publish_enabled,
                    ist_publish_slots_json, updated_at
                ) VALUES (1, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    paused = excluded.paused,
                    daily_video_target = excluded.daily_video_target,
                    auto_publish_enabled = excluded.auto_publish_enabled,
                    ist_publish_slots_json = excluded.ist_publish_slots_json,
                    updated_at = excluded.updated_at
                """,
                (
                    1 if ctrl.paused else 0,
                    ctrl.daily_video_target,
                    1 if ctrl.auto_publish_enabled else 0,
                    json.dumps(ctrl.ist_publish_slots),
                    now.isoformat(),
                ),
            )

    def add_log(self, component: str, message: str, level: str = "INFO") -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO activity_logs (level, component, message, created_at) VALUES (?, ?, ?, ?)",
                (level.upper(), component, message, now),
            )

    def list_logs(self, limit: int = 80) -> list[ActivityLogEntry]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            ActivityLogEntry(
                id=int(r["id"]),
                level=r["level"],
                component=r["component"],
                message=r["message"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]

    def save_insight(self, rec: MediaInsightRecord) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO media_insights (
                    topic_key, ig_media_id, window_label, plays, reach,
                    likes, comments, shares, saved, total_interactions,
                    avg_watch_time_sec, collected_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_key, window_label) DO UPDATE SET
                    plays = excluded.plays,
                    reach = excluded.reach,
                    likes = excluded.likes,
                    comments = excluded.comments,
                    shares = excluded.shares,
                    saved = excluded.saved,
                    total_interactions = excluded.total_interactions,
                    avg_watch_time_sec = excluded.avg_watch_time_sec,
                    collected_at = excluded.collected_at
                """,
                (
                    rec.topic_key,
                    rec.ig_media_id,
                    rec.window_label,
                    rec.plays,
                    rec.reach,
                    rec.likes,
                    rec.comments,
                    rec.shares,
                    rec.saved,
                    rec.total_interactions,
                    rec.avg_watch_time_sec,
                    rec.collected_at.isoformat(),
                ),
            )

    def list_insights(self, limit: int = 100) -> list[MediaInsightRecord]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM media_insights ORDER BY collected_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            MediaInsightRecord(
                topic_key=r["topic_key"],
                ig_media_id=r["ig_media_id"],
                window_label=r["window_label"],
                plays=int(r["plays"]),
                reach=int(r["reach"]),
                likes=int(r["likes"]),
                comments=int(r["comments"]),
                shares=int(r["shares"]),
                saved=int(r["saved"]),
                total_interactions=int(r["total_interactions"]),
                avg_watch_time_sec=(
                    float(r["avg_watch_time_sec"])
                    if r["avg_watch_time_sec"] is not None
                    else None
                ),
                collected_at=datetime.fromisoformat(r["collected_at"]),
            )
            for r in rows
        ]

    @staticmethod
    def _row_to_video(row: sqlite3.Row) -> VideoBuildRecord:
        return VideoBuildRecord(
            topic_key=row["topic_key"],
            mp4_path=row["mp4_path"],
            style_direction=row["style_direction"],
            voice_name=row["voice_name"],
            duration_sec=float(row["duration_sec"]),
            status=VideoStatus(row["status"]),
            qa_json=row["qa_json"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_system_controls(self) -> SystemControls:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM system_controls WHERE id = 1").fetchone()
        if row is None:
            now = datetime.now(timezone.utc)
            ctrl = SystemControls(updated_at=now)
            self.save_system_controls(ctrl)
            return ctrl
        return SystemControls(
            paused=bool(row["paused"]),
            daily_video_target=int(row["daily_video_target"]),
            auto_publish_enabled=bool(row["auto_publish_enabled"]),
            ist_publish_slots=json.loads(row["ist_publish_slots_json"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def save_system_controls(self, ctrl: SystemControls) -> None:
        now = datetime.now(timezone.utc)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO system_controls (
                    id, paused, daily_video_target, auto_publish_enabled,
                    ist_publish_slots_json, updated_at
                ) VALUES (1, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    paused = excluded.paused,
                    daily_video_target = excluded.daily_video_target,
                    auto_publish_enabled = excluded.auto_publish_enabled,
                    ist_publish_slots_json = excluded.ist_publish_slots_json,
                    updated_at = excluded.updated_at
                """,
                (
                    1 if ctrl.paused else 0,
                    ctrl.daily_video_target,
                    1 if ctrl.auto_publish_enabled else 0,
                    json.dumps(ctrl.ist_publish_slots),
                    now.isoformat(),
                ),
            )

    def add_log(self, component: str, message: str, level: str = "INFO") -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO activity_logs (level, component, message, created_at) VALUES (?, ?, ?, ?)",
                (level.upper(), component, message, now),
            )

    def list_logs(self, limit: int = 80) -> list[ActivityLogEntry]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            ActivityLogEntry(
                id=int(r["id"]),
                level=r["level"],
                component=r["component"],
                message=r["message"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]

    def save_insight(self, rec: MediaInsightRecord) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO media_insights (
                    topic_key, ig_media_id, window_label, plays, reach,
                    likes, comments, shares, saved, total_interactions,
                    avg_watch_time_sec, collected_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_key, window_label) DO UPDATE SET
                    plays = excluded.plays,
                    reach = excluded.reach,
                    likes = excluded.likes,
                    comments = excluded.comments,
                    shares = excluded.shares,
                    saved = excluded.saved,
                    total_interactions = excluded.total_interactions,
                    avg_watch_time_sec = excluded.avg_watch_time_sec,
                    collected_at = excluded.collected_at
                """,
                (
                    rec.topic_key,
                    rec.ig_media_id,
                    rec.window_label,
                    rec.plays,
                    rec.reach,
                    rec.likes,
                    rec.comments,
                    rec.shares,
                    rec.saved,
                    rec.total_interactions,
                    rec.avg_watch_time_sec,
                    rec.collected_at.isoformat(),
                ),
            )

    def list_insights(self, limit: int = 100) -> list[MediaInsightRecord]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM media_insights ORDER BY collected_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            MediaInsightRecord(
                topic_key=r["topic_key"],
                ig_media_id=r["ig_media_id"],
                window_label=r["window_label"],
                plays=int(r["plays"]),
                reach=int(r["reach"]),
                likes=int(r["likes"]),
                comments=int(r["comments"]),
                shares=int(r["shares"]),
                saved=int(r["saved"]),
                total_interactions=int(r["total_interactions"]),
                avg_watch_time_sec=(
                    float(r["avg_watch_time_sec"])
                    if r["avg_watch_time_sec"] is not None
                    else None
                ),
                collected_at=datetime.fromisoformat(r["collected_at"]),
            )
            for r in rows
        ]

    @staticmethod
    def _row_to_script(row: sqlite3.Row) -> VideoScriptRecord:
        from ai_brand.models import GeneratedScriptPayload, ScriptValidationResult

        return VideoScriptRecord(
            topic_key=row["topic_key"],
            payload=GeneratedScriptPayload.model_validate_json(row["payload_json"]),
            validation=ScriptValidationResult.model_validate_json(row["validation_json"]),
            source_excerpt=row["source_excerpt"],
            model_used=row["model_used"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_system_controls(self) -> SystemControls:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM system_controls WHERE id = 1").fetchone()
        if row is None:
            now = datetime.now(timezone.utc)
            ctrl = SystemControls(updated_at=now)
            self.save_system_controls(ctrl)
            return ctrl
        return SystemControls(
            paused=bool(row["paused"]),
            daily_video_target=int(row["daily_video_target"]),
            auto_publish_enabled=bool(row["auto_publish_enabled"]),
            ist_publish_slots=json.loads(row["ist_publish_slots_json"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def save_system_controls(self, ctrl: SystemControls) -> None:
        now = datetime.now(timezone.utc)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO system_controls (
                    id, paused, daily_video_target, auto_publish_enabled,
                    ist_publish_slots_json, updated_at
                ) VALUES (1, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    paused = excluded.paused,
                    daily_video_target = excluded.daily_video_target,
                    auto_publish_enabled = excluded.auto_publish_enabled,
                    ist_publish_slots_json = excluded.ist_publish_slots_json,
                    updated_at = excluded.updated_at
                """,
                (
                    1 if ctrl.paused else 0,
                    ctrl.daily_video_target,
                    1 if ctrl.auto_publish_enabled else 0,
                    json.dumps(ctrl.ist_publish_slots),
                    now.isoformat(),
                ),
            )

    def add_log(self, component: str, message: str, level: str = "INFO") -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO activity_logs (level, component, message, created_at) VALUES (?, ?, ?, ?)",
                (level.upper(), component, message, now),
            )

    def list_logs(self, limit: int = 80) -> list[ActivityLogEntry]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            ActivityLogEntry(
                id=int(r["id"]),
                level=r["level"],
                component=r["component"],
                message=r["message"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]

    def save_insight(self, rec: MediaInsightRecord) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO media_insights (
                    topic_key, ig_media_id, window_label, plays, reach,
                    likes, comments, shares, saved, total_interactions,
                    avg_watch_time_sec, collected_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_key, window_label) DO UPDATE SET
                    plays = excluded.plays,
                    reach = excluded.reach,
                    likes = excluded.likes,
                    comments = excluded.comments,
                    shares = excluded.shares,
                    saved = excluded.saved,
                    total_interactions = excluded.total_interactions,
                    avg_watch_time_sec = excluded.avg_watch_time_sec,
                    collected_at = excluded.collected_at
                """,
                (
                    rec.topic_key,
                    rec.ig_media_id,
                    rec.window_label,
                    rec.plays,
                    rec.reach,
                    rec.likes,
                    rec.comments,
                    rec.shares,
                    rec.saved,
                    rec.total_interactions,
                    rec.avg_watch_time_sec,
                    rec.collected_at.isoformat(),
                ),
            )

    def list_insights(self, limit: int = 100) -> list[MediaInsightRecord]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM media_insights ORDER BY collected_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            MediaInsightRecord(
                topic_key=r["topic_key"],
                ig_media_id=r["ig_media_id"],
                window_label=r["window_label"],
                plays=int(r["plays"]),
                reach=int(r["reach"]),
                likes=int(r["likes"]),
                comments=int(r["comments"]),
                shares=int(r["shares"]),
                saved=int(r["saved"]),
                total_interactions=int(r["total_interactions"]),
                avg_watch_time_sec=(
                    float(r["avg_watch_time_sec"])
                    if r["avg_watch_time_sec"] is not None
                    else None
                ),
                collected_at=datetime.fromisoformat(r["collected_at"]),
            )
            for r in rows
        ]

    @staticmethod
    def _row_to_topic(row: sqlite3.Row) -> VerifiedTopic:
        return VerifiedTopic(
            topic_key=row["topic_key"],
            source_id=row["source_id"],
            source_name=row["source_name"],
            category=SourceCategory(row["category"]),
            title=row["title"],
            url=row["url"],
            canonical_url=row["canonical_url"],
            published_at=(
                datetime.fromisoformat(row["published_at"])
                if row["published_at"]
                else None
            ),
            summary=row["summary"],
            verification=VerificationResult.model_validate_json(
                row["verification_json"]
            ),
            scores=ScoreBreakdown.model_validate_json(row["scores_json"]),
            total_score=float(row["total_score"]),
            status=TopicStatus(row["status"]),
            suggested_format=row["suggested_format"],
            discovered_at=datetime.fromisoformat(row["discovered_at"]),
        )
