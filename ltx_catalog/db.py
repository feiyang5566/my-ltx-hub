"""SQLite 访问层：连接、建表、时间助手。"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA busy_timeout=8000;

CREATE TABLE IF NOT EXISTS movies (
    code              TEXT PRIMARY KEY,
    title             TEXT,
    title_zh          TEXT,
    actors_json       TEXT,
    date              TEXT,
    maker             TEXT,
    cover             TEXT,
    shot              TEXT,
    url               TEXT,
    score             REAL,
    votes             INTEGER,
    pending           INTEGER,
    missing           INTEGER,
    waiting           INTEGER,
    added_at          INTEGER,
    director          TEXT,
    genres_json       TEXT,
    subtitle          TEXT,
    link              TEXT,
    links_json        TEXT,
    resources_json    TEXT NOT NULL DEFAULT '[]',
    has_link          INTEGER,
    link_id           TEXT,
    link_name         TEXT,
    link_pending      INTEGER,
    link_type         TEXT,
    size              INTEGER,
    raw_score         REAL,
    comments          INTEGER,
    people            INTEGER,
    likers            INTEGER,
    lists             INTEGER,
    movie_url         TEXT,
    raw_json          TEXT NOT NULL,
    content_hash      TEXT NOT NULL,
    source            TEXT NOT NULL,
    first_seen_at     TEXT NOT NULL,
    last_seen_at      TEXT NOT NULL,
    last_changed_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_movies_date  ON movies(date);
CREATE INDEX IF NOT EXISTS idx_movies_score ON movies(score);
CREATE INDEX IF NOT EXISTS idx_movies_maker ON movies(maker);
CREATE INDEX IF NOT EXISTS idx_movies_last_seen ON movies(last_seen_at);

CREATE TABLE IF NOT EXISTS movie_changes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    code           TEXT NOT NULL,
    changed_at     TEXT NOT NULL,
    changed_fields TEXT,
    old_hash       TEXT,
    new_hash       TEXT
);
CREATE INDEX IF NOT EXISTS idx_changes_code ON movie_changes(code);
CREATE INDEX IF NOT EXISTS idx_changes_time ON movie_changes(changed_at);

CREATE TABLE IF NOT EXISTS genres (
    gid        TEXT PRIMARY KEY,
    name_zh    TEXT,
    name_en    TEXT,
    name_ja    TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS actors (
    name       TEXT PRIMARY KEY,
    count      INTEGER,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS actor_avatars (
    name       TEXT PRIMARY KEY,
    avatar     TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sync_state (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS catalog_snapshots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    taken_at        TEXT NOT NULL,
    total           INTEGER,
    catalog_total   INTEGER,
    has_pending     INTEGER,
    details_pending INTEGER,
    snapshot        TEXT,
    updated_at_ms   INTEGER
);

CREATE TABLE IF NOT EXISTS crawl_queue (
    code          TEXT PRIMARY KEY,
    status        TEXT NOT NULL DEFAULT 'pending',   -- pending | retry | done | failed
    attempts      INTEGER NOT NULL DEFAULT 0,
    last_error    TEXT,
    next_retry_at TEXT,
    updated_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_queue_status ON crawl_queue(status, next_retry_at);

CREATE TABLE IF NOT EXISTS sync_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    status      TEXT NOT NULL,
    stats_json  TEXT,
    error       TEXT
);

CREATE TABLE IF NOT EXISTS movie_links (
    code         TEXT NOT NULL,
    resource_id  TEXT NOT NULL DEFAULT '',
    link         TEXT NOT NULL,
    link_type    TEXT,
    size         INTEGER,
    name         TEXT,
    claimed_at   TEXT NOT NULL,
    PRIMARY KEY (code, resource_id)
);
CREATE INDEX IF NOT EXISTS idx_movie_links_code ON movie_links(code);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(ts: str) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:
        return None


def connect(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
    except sqlite3.OperationalError:
        # 旧库缺列导致建索引失败：先建表→补列→再跑一次完整 SCHEMA
        pass
    _migrate(conn)
    conn.executescript(SCHEMA)
    return conn


def _cols(conn: sqlite3.Connection, table: str) -> set[str]:
    try:
        return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return set()


def _migrate(conn: sqlite3.Connection) -> None:
    """对早期版本（collect_test.py）生成的库做增量列补齐。"""
    alters = {
        "movies": [("shot", "TEXT"), ("resources_json", "TEXT NOT NULL DEFAULT '[]'"),
                   ("has_link", "INTEGER"), ("link_id", "TEXT"), ("link_name", "TEXT")],
        "crawl_queue": [("next_retry_at", "TEXT")],
    }
    for table, cols in alters.items():
        have = _cols(conn, table)
        for name, typ in cols:
            if have and name not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {typ}")
    conn.commit()


@contextmanager
def session(db_path: str) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
