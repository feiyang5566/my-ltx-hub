"""采集同步引擎：SSR 详情页 + sitemap 差集 + 断点续传 + 重试退避 + 变更检测。"""
from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from . import api, db, merger
from .config import Settings
from .ssr import SsrClient

INSERT_COLUMNS = (
    ("code", "title", "title_zh", "actors_json", "date", "maker", "cover", "shot", "url",
     "score", "votes", "pending", "missing", "waiting", "added_at", "director", "genres_json",
     "subtitle", "link", "links_json", "resources_json", "has_link", "link_id", "link_name",
     "link_pending", "link_type", "size", "raw_score",
     "comments", "people", "likers", "lists", "movie_url", "raw_json", "content_hash",
     "source", "first_seen_at", "last_seen_at", "last_changed_at")
)
UPDATE_COLUMNS = (
    "title", "title_zh", "actors_json", "date", "maker", "cover", "shot", "url", "score",
    "votes", "pending", "missing", "waiting", "added_at", "director", "genres_json",
    "subtitle", "link", "links_json", "resources_json", "has_link", "link_id", "link_name",
    "link_pending", "link_type", "size", "raw_score",
    "comments", "people", "likers", "lists", "movie_url", "raw_json", "content_hash",
    "source", "last_seen_at", "last_changed_at",
)


def save_metadata(conn: sqlite3.Connection, fp: dict) -> None:
    ts = db.now_iso()
    for gid, names in (fp.get("genres") or {}).items():
        names = list(names) + [None, None, None]
        conn.execute(
            "INSERT INTO genres(gid,name_zh,name_en,name_ja,updated_at) VALUES(?,?,?,?,?) "
            "ON CONFLICT(gid) DO UPDATE SET name_zh=excluded.name_zh,name_en=excluded.name_en,"
            "name_ja=excluded.name_ja,updated_at=excluded.updated_at",
            (gid, names[0], names[1], names[2], ts))
    for entry in (fp.get("actors") or []):
        if isinstance(entry, (list, tuple)) and entry:
            name = str(entry[0])
            cnt = entry[1] if len(entry) > 1 and isinstance(entry[1], int) else None
            conn.execute(
                "INSERT INTO actors(name,count,updated_at) VALUES(?,?,?) "
                "ON CONFLICT(name) DO UPDATE SET count=coalesce(excluded.count,actors.count),"
                "updated_at=excluded.updated_at", (name, cnt, ts))
    for name, url in (fp.get("avatars") or {}).items():
        conn.execute(
            "INSERT INTO actor_avatars(name,avatar,updated_at) VALUES(?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET avatar=excluded.avatar,updated_at=excluded.updated_at",
            (name, url, ts))
    if fp.get("total") or fp.get("catalogTotal"):
        conn.execute(
            "INSERT INTO catalog_snapshots(taken_at,total,catalog_total,has_pending,details_pending,"
            "snapshot,updated_at_ms) VALUES(?,?,?,?,?,?,?)",
            (ts, fp.get("total"), fp.get("catalogTotal"), int(bool(fp.get("hasPending"))),
             fp.get("detailsPending"), fp.get("snapshot"), fp.get("updated_at")))
    conn.execute(
        "INSERT INTO sync_state(key,value) VALUES('last_metadata_at',?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (ts,))


def upsert_item(conn: sqlite3.Connection, item: dict, source: str, movie_url: str) -> str:
    code = merger.normalize_code(item.get("code"))
    if not code:
        return "skipped"
    new = merger.item_to_row(item)
    row = conn.execute("SELECT * FROM movies WHERE code=?", (code,)).fetchone()
    ts = db.now_iso()
    if row is None:
        rec = merger.merge_item(None, new)
        h = merger.record_hash(rec)
        values = merger.record_to_row_tuple(rec, item, movie_url, ts, source, h)
        conn.execute(
            f"INSERT INTO movies({','.join(INSERT_COLUMNS)}) VALUES({','.join('?' * len(INSERT_COLUMNS))})",
            (code, *values))
        return "new"
    prev = merger.row_to_record(row)
    rec = merger.merge_item(prev, new)
    h = merger.record_hash(rec)
    if h == row["content_hash"]:
        conn.execute("UPDATE movies SET last_seen_at=? WHERE code=?", (ts, code))
        return "unchanged"
    changed = [k for k in (*merger.SCALAR_COLS, *merger.LIST_COLS, "link")
               if prev.get(k) != rec.get(k)]
    values = merger.record_to_row_tuple(rec, item, movie_url, ts, source, h)
    # record_to_row_tuple 顺序: 35 个内容列 + first_seen + last_seen + last_changed
    values_upd = values[:35] + (ts, ts)
    conn.execute(
        f"UPDATE movies SET {','.join(f'{c}=?' for c in UPDATE_COLUMNS)} WHERE code=?",
        (*values_upd, code))
    conn.execute(
        "INSERT INTO movie_changes(code,changed_at,changed_fields,old_hash,new_hash) VALUES(?,?,?,?,?)",
        (code, ts, ",".join(changed), row["content_hash"], h))
    return "updated"


class SyncEngine:
    def __init__(self, settings: Settings):
        self.s = settings
        self.ssr = SsrClient(settings.base_url, settings.timeout)

    # ---- 元数据 + 队列 ---------------------------------------------------
    def refresh_metadata(self, conn: sqlite3.Connection) -> dict:
        st = self.ssr.home_state()
        fp = st.get("firstPage") or {}
        save_metadata(conn, fp)
        for it in (fp.get("items") or []):
            upsert_item(conn, it, "home_ssr", f"{self.s.base_url}/movie/{merger.normalize_code(it.get('code'))}")
        return {"total": fp.get("total"), "catalog_total": fp.get("catalogTotal"),
                "status_counts": fp.get("statusCounts"), "details_pending": fp.get("detailsPending"),
                "snapshot": fp.get("snapshot"), "updated_at": fp.get("updated_at"),
                "home_items": len(fp.get("items") or [])}

    def refresh_queue(self, conn: sqlite3.Connection) -> dict:
        codes = self.ssr.sitemap_codes()
        ts = db.now_iso()
        existing = {r[0] for r in conn.execute("SELECT code FROM crawl_queue")}
        have = {r[0] for r in conn.execute("SELECT code FROM movies")}
        added = 0
        for c in codes:
            if c in have:
                if c in existing:
                    conn.execute("UPDATE crawl_queue SET status='done', updated_at=? "
                                 "WHERE code=? AND status IN ('pending','retry')", (ts, c))
                continue
            if c not in existing:
                conn.execute("INSERT OR IGNORE INTO crawl_queue(code,status,attempts,updated_at) "
                             "VALUES(?,?,?,?)", (c, "pending", 0, ts))
                added += 1
        # 已从 sitemap 消失且尚未采集的条目移除
        placeholders = ",".join("?" * len(codes)) if codes else "''"
        conn.execute(f"DELETE FROM crawl_queue WHERE status IN ('pending','retry') AND code NOT IN ({placeholders})",
                     tuple(codes) if codes else ())
        conn.execute("INSERT INTO sync_state(key,value) VALUES('sitemap_total',?) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(len(codes)),))
        conn.execute("INSERT INTO sync_state(key,value) VALUES('sitemap_at',?) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (ts,))
        return {"sitemap_codes": len(codes), "new_in_queue": added}

    def enqueue_refresh(self, conn: sqlite3.Connection) -> int:
        """把超过重抓周期的既有条目重新入队（检测已有影片数据变化）。"""
        cutoff = (datetime.now(timezone.utc) - timedelta(seconds=self.s.refresh_seconds)).strftime(
            "%Y-%m-%dT%H:%M:%SZ")
        codes = [r[0] for r in conn.execute(
            "SELECT code FROM movies WHERE last_seen_at < ?", (cutoff,))]
        ts = db.now_iso()
        for c in codes:
            conn.execute(
                "INSERT INTO crawl_queue(code,status,attempts,updated_at) VALUES(?,?,?,?) "
                "ON CONFLICT(code) DO UPDATE SET status='pending', attempts=0, updated_at=excluded.updated_at",
                (c, "pending", 0, ts))
        return len(codes)

    def process_queue(self, conn: sqlite3.Connection, max_items: Optional[int] = None,
                      delay: Optional[float] = None, progress=None) -> dict:
        delay = self.s.delay if delay is None else delay
        limit = max_items if max_items is not None else (self.s.max_items_per_run or None)
        stats = {"processed": 0, "new": 0, "updated": 0, "unchanged": 0, "failed": 0, "skipped_by_max": 0}
        while True:
            if limit is not None and stats["processed"] >= limit:
                break
            now = db.now_iso()
            row = conn.execute(
                "SELECT code, attempts FROM crawl_queue WHERE status IN ('pending','retry') "
                "AND (next_retry_at IS NULL OR next_retry_at <= ?) ORDER BY code LIMIT 1", (now,)).fetchone()
            if row is None:
                break
            code, attempts = row["code"], row["attempts"]
            try:
                item, fp = self.ssr.detail(code)
                if item is None:
                    raise ValueError("detail page has no item record")
                if fp:
                    save_metadata(conn, fp)
                res = upsert_item(conn, item, "detail_ssr", f"{self.s.base_url}/movie/{code}")
                conn.execute("UPDATE crawl_queue SET status='done', updated_at=?, last_error=NULL, "
                             "next_retry_at=NULL WHERE code=?", (db.now_iso(), code))
                stats[res] = stats.get(res, 0) + 1
            except Exception as e:  # 记录并退避重试
                attempts += 1
                if attempts >= self.s.max_retries:
                    conn.execute("UPDATE crawl_queue SET status='failed', attempts=?, last_error=?, "
                                 "updated_at=?, next_retry_at=NULL WHERE code=?",
                                 (attempts, repr(e), db.now_iso(), code))
                else:
                    backoff = min(60 * (2 ** (attempts - 1)), 3600)
                    nxt = (datetime.now(timezone.utc) + timedelta(seconds=backoff)).strftime(
                        "%Y-%m-%dT%H:%M:%SZ")
                    conn.execute("UPDATE crawl_queue SET status='retry', attempts=?, last_error=?, "
                                 "next_retry_at=?, updated_at=? WHERE code=?",
                                 (attempts, repr(e), nxt, db.now_iso(), code))
                stats["failed"] += 1
            stats["processed"] += 1
            conn.commit()
            if progress:
                progress(stats, code)
            if delay and stats["processed"] < (limit or 10**9):
                time.sleep(delay)
        return stats

    # ---- API 路径（可选，需要 Cookie） -----------------------------------
    def pull_via_api(self, conn: sqlite3.Connection, max_pages: Optional[int] = None,
                     delay: Optional[float] = None) -> dict:
        cookie = api.load_cookie_header(self.s.cookie_file)
        if not cookie:
            raise api.GateRequired(0, None, "未找到 cookie 文件；请用真实浏览器通过 Turnstile 后导出")
        client = api.LtxApiClient(self.s.base_url, cookie, timeout=self.s.timeout)
        delay = self.s.api_delay if delay is None else delay
        def run_once(state: dict) -> dict:
            stats = {"pages": 0, "new": 0, "updated": 0, "unchanged": 0, "failed": 0,
                     "from_offset": state.get("offset", 0)}
            for page in client.iterate_items(
                    limit=self.s.api_page_size, max_pages=max_pages, metadata=True,
                    start_offset=state.get("offset", 0) if state.get("snapshot") else 0,
                    snapshot=state.get("snapshot")):
                stats["pages"] += 1
                fp = {k: page.get(k) for k in (
                    "total", "catalogTotal", "statusCounts", "detailsPending", "snapshot",
                    "updated_at", "genres", "actors", "avatars", "hasPending")}
                if page.get("genres") or page.get("snapshot"):
                    save_metadata(conn, {**fp, "total": page.get("total") or page.get("catalogTotal")})
                items = page.get("items") or []
                for it in items:
                    res = upsert_item(conn, it, "api",
                                      f"{self.s.base_url}/movie/{merger.normalize_code(it.get('code'))}")
                    stats[res] = stats.get(res, 0) + 1
                state = {"offset": (page.get("offset") or 0) + len(items),
                         "snapshot": page.get("snapshot"), "total": page.get("total")}
                conn.execute(
                    "INSERT INTO sync_state(key,value) VALUES('api_resume',?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (json.dumps(state),))
                conn.commit()
                stats["offset"] = state["offset"]
                stats["total"] = state["total"]
                if delay:
                    time.sleep(delay)
            if state.get("total") and state.get("offset", 0) >= state["total"]:
                # 本轮扫描完整个目录：清断点，下次从头重扫以检测变化
                conn.execute("INSERT INTO sync_state(key,value) VALUES('api_resume','{}') "
                             "ON CONFLICT(key) DO UPDATE SET value='{}'")
                conn.commit()
                stats["completed_full_scan"] = True
            return stats

        row = conn.execute("SELECT value FROM sync_state WHERE key='api_resume'").fetchone()
        state = json.loads(row[0]) if row and row[0] else {}
        try:
            return run_once(state)
        except api.ApiError as e:
            if e.status in (400, 404, 409, 410):
                # snapshot 过期/无效：清断点从头来
                conn.execute("INSERT INTO sync_state(key,value) VALUES('api_resume','{}') "
                             "ON CONFLICT(key) DO UPDATE SET value='{}'")
                conn.commit()
                return run_once({})
            raise

    # ---- 调度入口 --------------------------------------------------------
    def run(self, kind: str, max_items: Optional[int] = None, delay: Optional[float] = None,
            progress=None) -> dict:
        ts = db.now_iso()
        conn = db.connect(self.s.db_path)
        cur = conn.execute("INSERT INTO sync_runs(kind,started_at,status) VALUES(?,?,?)",
                           (kind, ts, "running"))
        run_id = cur.lastrowid
        conn.commit()
        stats: dict = {"kind": kind}
        try:
            if kind in ("full", "incremental"):
                stats["metadata"] = self.refresh_metadata(conn)
                stats["queue"] = self.refresh_queue(conn)
                has_cookie = bool(api.load_cookie_header(self.s.cookie_file))
                if kind == "incremental" and not has_cookie:
                    stats["refresh_enqueued"] = self.enqueue_refresh(conn)
                conn.commit()
                if has_cookie:
                    # 有浏览器会话时：每日重扫全目录，由 content_hash 识别变化
                    stats["api"] = self.pull_via_api(conn, max_pages=None, delay=delay)
                    conn.execute(
                        "UPDATE crawl_queue SET status='done', updated_at=? "
                        "WHERE status IN ('pending','retry') AND code IN (SELECT code FROM movies)",
                        (db.now_iso(),))
                    conn.commit()
                stats["details"] = self.process_queue(conn, max_items=max_items, delay=delay, progress=progress)
            elif kind == "api":
                stats["api"] = self.pull_via_api(conn, max_pages=max_items, delay=delay)
            elif kind == "queue":
                stats["details"] = self.process_queue(conn, max_items=max_items, delay=delay, progress=progress)
            else:
                raise ValueError(f"unknown sync kind: {kind}")
            status = "ok"
        except Exception as e:
            status = "error"
            stats["error"] = repr(e)
            conn.execute("UPDATE sync_runs SET finished_at=?, status=?, stats_json=?, error=? WHERE id=?",
                         (db.now_iso(), status, json.dumps(stats, ensure_ascii=False), repr(e), run_id))
            conn.commit()
            conn.close()
            raise
        conn.execute("UPDATE sync_runs SET finished_at=?, status=?, stats_json=? WHERE id=?",
                     (db.now_iso(), status, json.dumps(stats, ensure_ascii=False), run_id))
        conn.commit()
        conn.close()
        return {"run_id": run_id, **stats}


def stats_snapshot(db_path: str) -> dict:
    conn = db.connect(db_path)
    try:
        one = lambda q: conn.execute(q).fetchone()[0]
        last_run = conn.execute("SELECT * FROM sync_runs ORDER BY id DESC LIMIT 1").fetchone()
        latest_snap = conn.execute("SELECT * FROM catalog_snapshots ORDER BY id DESC LIMIT 1").fetchone()
        return {
            "movies": one("SELECT count(*) FROM movies"),
            "with_genres": one("SELECT count(*) FROM movies WHERE genres_json != '[]'"),
            "pending_movies": one("SELECT count(*) FROM movies WHERE pending=1"),
            "genres": one("SELECT count(*) FROM genres"),
            "actors": one("SELECT count(*) FROM actors"),
            "changes": one("SELECT count(*) FROM movie_changes"),
            "queue": {r[0]: r[1] for r in conn.execute(
                "SELECT status, count(*) FROM crawl_queue GROUP BY status")},
            "catalog_total": latest_snap["catalog_total"] if latest_snap else None,
            "catalog_snapshot": dict(latest_snap) if latest_snap else None,
            "last_run": dict(last_run) if last_run else None,
            "last_change_at": one("SELECT coalesce(max(changed_at),'') FROM movie_changes"),
            "links": one("SELECT count(*) FROM movie_links"),
            "links_codes": one("SELECT count(DISTINCT code) FROM movie_links"),
            "claim_quota": (lambda r: json.loads(r["value"]) if r else None)(
                conn.execute("SELECT value FROM sync_state WHERE key='claim_quota'").fetchone()),
        }
    finally:
        conn.close()
