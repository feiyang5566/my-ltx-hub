"""字段映射与合并规则（移植自原项目 05-ltx-api-hook.js / 01-ltx-utils-storage.js / 06-ltx-export-autoscroll.js）。"""
from __future__ import annotations

import hashlib
import json
from typing import Any

# JSON 里出现的全部可入库字段（站点 camelCase 与 snake_case 混用）
JSON_KEY_TO_COL = {
    "title": "title", "title_zh": "title_zh", "date": "date", "maker": "maker",
    "cover": "cover", "shot": "shot", "url": "url", "score": "score", "votes": "votes",
    "pending": "pending", "missing": "missing", "waiting": "waiting",
    "added_at": "added_at", "director": "director", "subtitle": "subtitle",
    "linkPending": "link_pending", "linkType": "link_type", "size": "size",
    "rawScore": "raw_score", "comments": "comments", "people": "people",
    "likers": "likers", "lists": "lists",
    "hasLink": "has_link", "linkId": "link_id", "linkName": "link_name",
}
BOOL_COLS = ("pending", "missing", "waiting", "link_pending", "has_link")

SCALAR_COLS = tuple(JSON_KEY_TO_COL.values())
# 列表字段：json 列名
LIST_COLS = {"actors": "actors_json", "genres": "genres_json", "links": "links_json",
             "resources": "resources_json"}

# 06-ltx-export-autoscroll.js 的 CSV_HEADERS
CSV_HEADERS = ["code", "title", "title_zh", "actors", "maker", "date", "score", "rawScore",
               "votes", "added_at", "pending", "url", "cover", "shot", "subtitle", "link"]

# 链接字段族（05-ltx-api-hook.js LINK_FIELDS）
LINK_FIELDS = ("link", "links", "magnet", "magnets", "ed2k", "ed2ks", "download",
               "downloads", "torrents", "files", "sources")


def normalize_code(raw: Any) -> str:
    return str(raw or "").strip().upper()


def is_empty(v: Any) -> bool:
    return v is None or v == "" or v == [] or v == {}


def item_to_row(item: dict) -> dict:
    """把站点 JSON 的一支影片转成 db 列字典。"""
    row: dict[str, Any] = {"code": normalize_code(item.get("code"))}
    for jkey, col in JSON_KEY_TO_COL.items():
        v = item.get(jkey)
        if col in BOOL_COLS and v is not None:
            v = int(bool(v))
        row[col] = v
    row["actors"] = list(item.get("actors") or [])
    row["genres"] = list(item.get("genres") or [])
    row["links"] = [str(x) for x in (item.get("links") or [])] if isinstance(item.get("links"), list) else []
    res = item.get("resources")
    row["resources"] = res if isinstance(res, list) else []
    names = [str(r.get("name") or "").strip() for r in row["resources"] if isinstance(r, dict)]
    row["link"] = "\n".join(n for n in names if n)
    return row


def merge_item(prev: dict | None, new: dict) -> dict:
    """空值不覆盖、非空覆盖、列表覆盖、link 族合并去重（\n 连接）。"""
    out = dict(prev or {})
    for k, v in new.items():
        if k in LIST_COLS or k == "code":
            continue
        if is_empty(v):
            continue
        out[k] = v
    for k in LIST_COLS:
        v = new.get(k)
        if v is not None and (v != [] or is_empty(out.get(k))):
            out[k] = v
    merged: list[str] = []
    for src in (out.get("links") or []):
        s = str(src).strip() if src is not None else ""
        if s and s not in merged:
            merged.append(s)
    for src in (new.get("links") or []):
        s = str(src).strip() if src is not None else ""
        if s and s not in merged:
            merged.append(s)
    if merged:
        out["links"] = merged
        out["link"] = "\n".join(merged)
    elif new.get("link"):
        out["link"] = new["link"]
    elif out.get("link") is None:
        out["link"] = ""
    return out


def record_hash(rec: dict) -> str:
    """规范化哈希：布尔→int，空串/空列表等同缺失，避免假变更。

    `score` 不入哈希：站点评分在 votes/rawScore 不变时也会随目录重算漂移
    （实测同一批 votes=668、rawScore=4.34 下 score 4.7979998 → 4.7977337），
    入哈希会让每次重扫都误报变更。score 仍照常落库为最新值。
    """
    payload = {}
    for k in (*SCALAR_COLS, *LIST_COLS, "link"):
        if k == "score":
            continue
        v = rec.get(k)
        if isinstance(v, bool):
            v = int(v)
        elif isinstance(v, float) and v.is_integer():
            v = int(v)
        if v == "":
            v = None
        if isinstance(v, list) and not v:
            v = None
        payload[k] = v
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def row_to_record(row: Any) -> dict:
    rec = {c: row[c] for c in SCALAR_COLS}
    rec["actors"] = json.loads(row["actors_json"] or "[]")
    rec["genres"] = json.loads(row["genres_json"] or "[]")
    rec["links"] = json.loads(row["links_json"] or "[]")
    try:
        rec["resources"] = json.loads(row["resources_json"] or "[]")
    except (IndexError, KeyError):
        rec["resources"] = []
    rec["link"] = row["link"] or ""
    return rec


def record_to_row_tuple(rec: dict, item: dict, movie_url: str, ts: str, source: str,
                        content_hash: str) -> tuple:
    """返回 32 个内容列 + 三个时间戳（first_seen/last_seen/last_changed），顺序与 INSERT_COLUMNS 一致。"""
    return (rec.get("title"), rec.get("title_zh"),
            json.dumps(rec.get("actors") or [], ensure_ascii=False), rec.get("date"),
            rec.get("maker"), rec.get("cover"), rec.get("shot"), rec.get("url"),
            rec.get("score"), rec.get("votes"), int(bool(rec.get("pending"))),
            int(bool(rec.get("missing"))), int(bool(rec.get("waiting"))), rec.get("added_at"),
            rec.get("director"), json.dumps(rec.get("genres") or [], ensure_ascii=False),
            rec.get("subtitle"), rec.get("link") or "",
            json.dumps(rec.get("links") or [], ensure_ascii=False),
            json.dumps(rec.get("resources") or [], ensure_ascii=False),
            int(bool(rec.get("has_link"))), rec.get("link_id"), rec.get("link_name"),
            int(bool(rec.get("link_pending"))), rec.get("link_type"), rec.get("size"),
            rec.get("raw_score"), rec.get("comments"), rec.get("people"), rec.get("likers"),
            rec.get("lists"), movie_url, json.dumps(item, ensure_ascii=False), content_hash,
            source, ts, ts, ts)


def export_columns(rec: dict) -> list[Any]:
    """按 CSV_HEADERS 输出一行值；actors 用 ' / ' 连接；pending 为 TRUE/FALSE。"""
    out = []
    for h in CSV_HEADERS:
        if h == "actors":
            out.append(" / ".join(rec.get("actors") or []))
        elif h == "pending":
            out.append("TRUE" if rec.get("pending") else "FALSE")
        elif h == "added_at":
            v = rec.get("added_at")
            if isinstance(v, (int, float)):
                from datetime import datetime, timezone
                out.append(datetime.fromtimestamp(v / 1000, tz=timezone.utc).isoformat())
            else:
                out.append(v or "")
        elif h == "rawScore":
            out.append(rec.get("raw_score") if rec.get("raw_score") is not None else "")
        else:
            v = rec.get(h)
            out.append("" if v is None else v)
    return out
