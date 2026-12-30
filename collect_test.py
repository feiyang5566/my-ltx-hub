"""collect_test.py — LTXLIB 公开目录 小规模采集试验（真实数据 → SQLite）

数据来源（全部为正常浏览器 GET，200，无登录/无验证码/无限流绕过）：
  1. GET /                      → HTML 内 <script id="__LTX_INIT__"> 的 firstPage：
        items(60), total, catalogTotal, statusCounts, detailsPending, snapshot, updated_at,
        genres{code:[zh,en,ja]}, actors[[name,count]...], avatars{name:url}
  2. GET /sitemap.xml           → 全部 /movie/<code> URL（16,919 条，去重后 16,919）
  3. GET /movie/<code>          → HTML 内 __LTX_INIT__.firstPage.items[0] = 单条影片完整记录（26~27 字段）

字段映射与合并规则移植自原项目 js/01-ltx-utils-storage.js + js/05-ltx-api-hook.js：
  - code = String(code).trim().toUpperCase() 作为唯一键去重
  - 新值为 None/空串/空数组时不覆盖已有非空值；非空新值覆盖旧值（浅合并，逐字段）
  - link 字段族（link/links/magnet/magnets/ed2k/ed2ks/download/downloads/torrents/files/sources）
    合并去重后以 '\n' 连接，同时保留 links 数组
  - 每次入库计算 content_hash，变化则写入 movie_changes 并更新字段
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

import requests

BASE = "https://ltxlib.dpdns.org"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
INIT_RE = re.compile(r'<script type="application/json" id="__LTX_INIT__">(.*?)</script>', re.S)

# --- 原项目 05-ltx-api-hook.js 的链接字段族与合并规则 -----------------------
LINK_FIELDS = ("link", "links", "magnet", "magnets", "ed2k", "ed2ks", "download",
               "downloads", "torrents", "files", "sources")
# --- 01-ltx-utils-storage.js 的可编辑字段 ----------------------------------
EDITABLE_FIELDS = ("title", "link", "actors", "cover", "maker", "date", "director",
                   "genres", "shot")

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS movies (
    code              TEXT PRIMARY KEY,
    title             TEXT,
    title_zh          TEXT,
    actors_json       TEXT,
    date              TEXT,
    maker             TEXT,
    cover             TEXT,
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

CREATE TABLE IF NOT EXISTS movie_changes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    code         TEXT NOT NULL,
    changed_at   TEXT NOT NULL,
    changed_fields TEXT,
    old_hash     TEXT,
    new_hash     TEXT
);

CREATE TABLE IF NOT EXISTS genres (
    gid      TEXT PRIMARY KEY,
    name_zh  TEXT,
    name_en  TEXT,
    name_ja  TEXT,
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
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    taken_at       TEXT NOT NULL,
    total          INTEGER,
    catalog_total  INTEGER,
    has_pending    INTEGER,
    details_pending INTEGER,
    snapshot       TEXT,
    updated_at_ms  INTEGER
);

CREATE TABLE IF NOT EXISTS crawl_queue (
    code       TEXT PRIMARY KEY,
    status     TEXT NOT NULL DEFAULT 'pending',
    attempts   INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    updated_at TEXT NOT NULL
);
"""

# 入数据库标量列（除 code 外）
SCALAR_COLS = ("title", "title_zh", "date", "maker", "cover", "url", "score", "votes",
               "pending", "missing", "waiting", "added_at", "director", "subtitle",
               "link_pending", "link_type", "size", "raw_score", "comments", "people",
               "likers", "lists")
# JSON 中的键名 → 数据库列名（站点为 camelCase 与 snake_case 混用）
JSON_KEY_TO_COL = {
    "title": "title", "title_zh": "title_zh", "date": "date", "maker": "maker",
    "cover": "cover", "url": "url", "score": "score", "votes": "votes",
    "pending": "pending", "missing": "missing", "waiting": "waiting",
    "added_at": "added_at", "director": "director", "subtitle": "subtitle",
    "linkPending": "link_pending", "linkType": "link_type", "size": "size",
    "rawScore": "raw_score", "comments": "comments", "people": "people",
    "likers": "likers", "lists": "lists",
}
BOOL_COLS = ("pending", "missing", "waiting", "link_pending")
LIST_COLS = {"actors": "actors_json", "genres": "genres_json", "links": "links_json"}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_code(raw: Any) -> str:
    return str(raw or "").strip().upper()


def is_empty(v: Any) -> bool:
    return v is None or v == "" or v == [] or v == {}


def merge_item(prev: Optional[dict], new: dict) -> dict:
    """移植 05-ltx-api-hook.js mergeResponseData 的逐字段合并规则。prev/new 为已构造的扁平字段字典。"""
    out = dict(prev or {})
    for k, v in new.items():
        if k in LIST_COLS:
            continue
        if is_empty(v):
            continue
        out[k] = v
    # 列表字段：新非空覆盖
    for k, col in LIST_COLS.items():
        v = new.get(k)
        if v is not None and (v != [] or is_empty(out.get(k))):
            out[k] = v
    # 链接字段族合并去重（仅当新值非空）
    merged_links = []
    for src in (out.get("links") or []):
        if isinstance(src, str) and src.strip() and src.strip() not in merged_links:
            merged_links.append(src.strip())
    for raw in (new.get("links") or []):
        if isinstance(raw, str) and raw.strip() and raw.strip() not in merged_links:
            merged_links.append(raw.strip())
    if merged_links:
        out["links"] = merged_links
        out["link"] = "\n".join(merged_links)
    return out


def fetch_state(session: requests.Session, path: str) -> Optional[dict]:
    r = session.get(BASE + path, timeout=60)
    if r.status_code != 200:
        print(f"  [warn] GET {path} -> HTTP {r.status_code}", file=sys.stderr)
        return None
    m = INIT_RE.search(r.text)
    if not m:
        print(f"  [warn] GET {path} 无 __LTX_INIT__", file=sys.stderr)
        return None
    return json.loads(m.group(1))


def db_connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def save_metadata(conn: sqlite3.Connection, first_page: dict) -> None:
    ts = now_iso()
    with conn:
        for gid, names in (first_page.get("genres") or {}).items():
            names = list(names) + [None] * 3
            conn.execute(
                "INSERT INTO genres(gid,name_zh,name_en,name_ja,updated_at) VALUES(?,?,?,?,?) "
                "ON CONFLICT(gid) DO UPDATE SET name_zh=excluded.name_zh, name_en=excluded.name_en, "
                "name_ja=excluded.name_ja, updated_at=excluded.updated_at",
                (gid, names[0], names[1], names[2], ts))
        for entry in (first_page.get("actors") or []):
            if isinstance(entry, (list, tuple)) and entry:
                name = str(entry[0])
                cnt = entry[1] if len(entry) > 1 and isinstance(entry[1], int) else None
                conn.execute(
                    "INSERT INTO actors(name,count,updated_at) VALUES(?,?,?) "
                    "ON CONFLICT(name) DO UPDATE SET count=coalesce(excluded.count, actors.count), "
                    "updated_at=excluded.updated_at", (name, cnt, ts))
        for name, url in (first_page.get("avatars") or {}).items():
            conn.execute(
                "INSERT INTO actor_avatars(name,avatar,updated_at) VALUES(?,?,?) "
                "ON CONFLICT(name) DO UPDATE SET avatar=excluded.avatar, updated_at=excluded.updated_at",
                (name, url, ts))
        conn.execute(
            "INSERT INTO catalog_snapshots(taken_at,total,catalog_total,has_pending,details_pending,"
            "snapshot,updated_at_ms) VALUES(?,?,?,?,?,?,?)",
            (ts, first_page.get("total"), first_page.get("catalogTotal"),
             1 if first_page.get("hasPending") else 0, first_page.get("detailsPending"),
             first_page.get("snapshot"), first_page.get("updated_at")))


def item_to_row(item: dict) -> dict:
    code = normalize_code(item.get("code"))
    row: dict[str, Any] = {"code": code}
    for jkey, col in JSON_KEY_TO_COL.items():
        v = item.get(jkey)
        if col in BOOL_COLS and v is not None:
            v = int(bool(v))
        row[col] = v
    row["actors"] = list(item.get("actors") or [])
    row["genres"] = list(item.get("genres") or [])
    raw_links = item.get("links")
    links = [str(x) for x in raw_links] if isinstance(raw_links, list) else []
    link_value = item.get("link")
    if isinstance(link_value, str):
        links = [ln.strip() for ln in link_value.split("\n") if ln.strip()] + links
    row["links"] = list(dict.fromkeys(links))
    row["link"] = item.get("link") or ("\n".join(row["links"]) if row["links"] else "")
    return row


def row_to_record(row: sqlite3.Row) -> dict:
    rec = {c: row[c] for c in SCALAR_COLS}
    rec["actors"] = json.loads(row["actors_json"] or "[]")
    rec["genres"] = json.loads(row["genres_json"] or "[]")
    rec["links"] = json.loads(row["links_json"] or "[]")
    rec["link"] = row["link"] or ""
    return rec


def record_hash(rec: dict) -> str:
    payload = {}
    for k in (*SCALAR_COLS, *LIST_COLS, "link"):
        v = rec.get(k)
        if isinstance(v, bool):
            v = int(v)
        if v == "":
            v = None  # 空串与缺失视为同一状态，避免首次插入/再次合并产生假变更
        if isinstance(v, list) and not v:
            v = None
        payload[k] = v
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def upsert_item(conn: sqlite3.Connection, item: dict, source: str, movie_url: str) -> str:
    """返回 'new' | 'updated' | 'unchanged'。"""
    new = item_to_row(item)
    code = new["code"]
    if not code:
        return "unchanged"
    cur = conn.execute("SELECT * FROM movies WHERE code=?", (code,))
    row = cur.fetchone()
    ts = now_iso()
    if row is None:
        rec = merge_item(None, new)
        h = record_hash(rec)
        conn.execute(
            f"INSERT INTO movies(code,title,title_zh,actors_json,date,maker,cover,url,score,votes,"
            f"pending,missing,waiting,added_at,director,genres_json,subtitle,link,links_json,"
            f"link_pending,link_type,size,raw_score,comments,people,likers,lists,movie_url,raw_json,"
            f"content_hash,source,first_seen_at,last_seen_at,last_changed_at) "
            "VALUES(" + ",".join("?" * 34) + ")",
            (code, rec.get("title"), rec.get("title_zh"),
             json.dumps(rec.get("actors") or [], ensure_ascii=False), rec.get("date"),
             rec.get("maker"), rec.get("cover"), rec.get("url"), rec.get("score"),
             rec.get("votes"), int(bool(rec.get("pending"))), int(bool(rec.get("missing"))),
             int(bool(rec.get("waiting"))), rec.get("added_at"), rec.get("director"),
             json.dumps(rec.get("genres") or [], ensure_ascii=False), rec.get("subtitle"),
             rec.get("link") or "", json.dumps(rec.get("links") or [], ensure_ascii=False),
             int(bool(rec.get("link_pending"))), rec.get("link_type"), rec.get("size"),
             rec.get("raw_score"), rec.get("comments"), rec.get("people"), rec.get("likers"),
             rec.get("lists"), movie_url, json.dumps(item, ensure_ascii=False), h, source,
             ts, ts, ts))
        return "new"
    prev = row_to_record(row)
    # 旧的 raw_json 作为真实原始数据保留不覆盖，仅保存 latest raw
    rec = merge_item(prev, new)
    h = record_hash(rec)
    if h == row["content_hash"]:
        conn.execute("UPDATE movies SET last_seen_at=? WHERE code=?", (ts, code))
        return "unchanged"
    changed = [k for k in (*SCALAR_COLS, *LIST_COLS, "link") if prev.get(k) != rec.get(k)]
    conn.execute(
        "UPDATE movies SET title=?,title_zh=?,actors_json=?,date=?,maker=?,cover=?,url=?,score=?,"
        "votes=?,pending=?,missing=?,waiting=?,added_at=?,director=?,genres_json=?,subtitle=?,"
        "link=?,links_json=?,link_pending=?,link_type=?,size=?,raw_score=?,comments=?,people=?,"
        "likers=?,lists=?,movie_url=?,raw_json=?,content_hash=?,source=?,last_seen_at=?,"
        "last_changed_at=? WHERE code=?",
        (rec.get("title"), rec.get("title_zh"),
         json.dumps(rec.get("actors") or [], ensure_ascii=False), rec.get("date"),
         rec.get("maker"), rec.get("cover"), rec.get("url"), rec.get("score"), rec.get("votes"),
         int(bool(rec.get("pending"))), int(bool(rec.get("missing"))), int(bool(rec.get("waiting"))),
         rec.get("added_at"), rec.get("director"),
         json.dumps(rec.get("genres") or [], ensure_ascii=False), rec.get("subtitle"),
         rec.get("link") or "", json.dumps(rec.get("links") or [], ensure_ascii=False),
         int(bool(rec.get("link_pending"))), rec.get("link_type"), rec.get("size"),
         rec.get("raw_score"), rec.get("comments"), rec.get("people"), rec.get("likers"),
         rec.get("lists"), movie_url, json.dumps(item, ensure_ascii=False), h, source, ts, ts, code))
    conn.execute("INSERT INTO movie_changes(code,changed_at,changed_fields,old_hash,new_hash) "
                 "VALUES(?,?,?,?,?)", (code, ts, ",".join(changed), row["content_hash"], h))
    return "updated"


def sitemap_codes(session: requests.Session) -> list[str]:
    r = session.get(BASE + "/sitemap.xml", timeout=90)
    r.raise_for_status()
    codes = re.findall(r"<loc>https://ltxlib\.dpdns\.org/movie/([^<]+)</loc>", r.text)
    return sorted({normalize_code(c) for c in codes if c})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/ltx_catalog.sqlite")
    ap.add_argument("--limit", type=int, default=20, help="本次最多抓取的详情页数量")
    ap.add_argument("--delay", type=float, default=0.8, help="详情页请求间隔秒")
    ap.add_argument("--codes", default="", help="逗号分隔，覆盖默认取样")
    args = ap.parse_args()

    Path(args.db).parent.mkdir(parents=True, exist_ok=True)
    conn = db_connect(args.db)
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
                      "Referer": BASE + "/", "Accept-Language": "zh-CN,zh;q=0.9"})

    # 1) 首页状态：目录总数 + 字典元数据
    home = fetch_state(s, "/")
    if not home:
        print("首页状态获取失败", file=sys.stderr)
        return 1
    fp = home.get("firstPage") or {}
    save_metadata(conn, fp)
    print(f"[home] items={len(fp.get('items') or [])} total={fp.get('total')} "
          f"catalogTotal={fp.get('catalogTotal')} statusCounts={fp.get('statusCounts')} "
          f"detailsPending={fp.get('detailsPending')} snapshot={str(fp.get('snapshot'))[:16]}...")
    for it in (fp.get("items") or []):
        upsert_item(conn, it, "home_ssr", f"{BASE}/movie/{normalize_code(it.get('code'))}")
    conn.commit()

    # 2) sitemap：全量 code 清单，与 DB 求差集 → crawl_queue
    codes = sitemap_codes(s)
    with conn:
        conn.execute("DELETE FROM crawl_queue")
        for c in codes:
            conn.execute("INSERT OR IGNORE INTO crawl_queue(code,status,attempts,updated_at) "
                         "VALUES(?,?,?,?)", (c, "pending", 0, now_iso()))
        conn.execute("INSERT INTO sync_state(key,value) VALUES('sitemap_total',?) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(len(codes)),))
    print(f"[sitemap] codes={len(codes)}")

    # 3) 取样明细：优先取 DB 中尚缺的 code
    if args.codes:
        picked = [normalize_code(x) for x in args.codes.split(",") if x.strip()]
    else:
        known = {r[0] for r in conn.execute("SELECT code FROM movies")}
        missing = [c for c in codes if c not in known]
        picked = (missing or codes)[:args.limit]
    print(f"[detail] 抓取 {len(picked)} 条: {picked[:8]}{'...' if len(picked) > 8 else ''}")

    stats = {"new": 0, "updated": 0, "unchanged": 0, "failed": 0}
    for i, code in enumerate(picked):
        url = f"{BASE}/movie/{code}"
        try:
            st = fetch_state(s, f"/movie/{code}")
            item = None
            if st:
                fp2 = st.get("firstPage") or {}
                items = fp2.get("items") or []
                item = items[0] if items else None
                save_metadata(conn, fp2)
            if not item:
                raise ValueError("页面未包含影片记录")
            with conn:
                res = upsert_item(conn, item, "detail_ssr", url)
                conn.execute("UPDATE crawl_queue SET status='done', updated_at=? WHERE code=?",
                             (now_iso(), code))
            stats[res] += 1
            print(f"  {i+1:>3}/{len(picked)} {code} -> {res} "
                  f"({" | ".join(item.get("actors") or [])})")
        except Exception as e:  # 失败重试留给后续正式服务；此处记录
            stats["failed"] += 1
            with conn:
                conn.execute("UPDATE crawl_queue SET status='failed', attempts=attempts+1, "
                             "last_error=?, updated_at=? WHERE code=?",
                             (repr(e), now_iso(), code))
            print(f"  {i+1:>3}/{len(picked)} {code} FAILED: {e!r}", file=sys.stderr)
        if i + 1 < len(picked):
            time.sleep(args.delay)

    print("[stats]", stats)
    print("[db] movies=%d genres=%d actors=%d changes=%d" % (
        conn.execute("SELECT count(*) FROM movies").fetchone()[0],
        conn.execute("SELECT count(*) FROM genres").fetchone()[0],
        conn.execute("SELECT count(*) FROM actors").fetchone()[0],
        conn.execute("SELECT count(*) FROM movie_changes").fetchone()[0]))
    conn.commit()
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
