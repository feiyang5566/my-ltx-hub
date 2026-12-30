"""JSON / CSV 导出（列与格式沿用 06-ltx-export-autoscroll.js 的 CSV_HEADERS 规则）。"""
from __future__ import annotations

import csv
import io
import json
import sqlite3
from typing import Iterable, Optional

from . import merger


def _rows(conn: sqlite3.Connection, status: Optional[str] = None, since: Optional[str] = None,
          q: Optional[str] = None) -> list:
    where = ["1=1"]
    args: list = []
    if status == "ok":
        where.append("pending=0")
    elif status == "pending":
        where.append("pending=1")
    if since:
        where.append("last_changed_at >= ?")
        args.append(since)
    if q:
        where.append("(code LIKE ? OR title LIKE ? OR title_zh LIKE ? OR actors_json LIKE ?)")
        like = f"%{q}%"
        args += [like, like, like, like]
    sql = f"SELECT * FROM movies WHERE {' AND '.join(where)} ORDER BY code"
    return conn.execute(sql, args).fetchall()


def rows_to_json(row) -> dict:
    rec = {
        "code": row["code"], "title": row["title"], "title_zh": row["title_zh"],
        "actors": json.loads(row["actors_json"] or "[]"),
        "date": row["date"], "maker": row["maker"], "cover": row["cover"], "shot": row["shot"],
        "url": row["url"], "score": row["score"], "rawScore": row["raw_score"],
        "votes": row["votes"], "pending": bool(row["pending"]), "missing": bool(row["missing"]),
        "waiting": bool(row["waiting"]), "added_at": row["added_at"], "director": row["director"],
        "genres": json.loads(row["genres_json"] or "[]"), "subtitle": row["subtitle"],
        "link": row["link"], "links": json.loads(row["links_json"] or "[]"),
        "resources": json.loads(row["resources_json"] or "[]") if "resources_json" in row.keys() else [],
        "linkPending": bool(row["link_pending"]), "linkType": row["link_type"],
        "size": row["size"], "comments": row["comments"], "people": row["people"],
        "likers": row["likers"], "lists": row["lists"],
        "first_seen_at": row["first_seen_at"], "last_seen_at": row["last_seen_at"],
        "last_changed_at": row["last_changed_at"], "source": row["source"],
    }
    return rec


def export_json(conn: sqlite3.Connection, status: Optional[str] = None, since: Optional[str] = None,
                q: Optional[str] = None, limit: Optional[int] = None) -> dict:
    rows = _rows(conn, status, since, q)
    if limit:
        rows = rows[:limit]
    return {"exportedAt": __import__("datetime").datetime.now().astimezone().isoformat(),
            "count": len(rows), "items": [rows_to_json(r) for r in rows]}


def export_csv_text(conn: sqlite3.Connection, status: Optional[str] = None, since: Optional[str] = None,
                    q: Optional[str] = None, limit: Optional[int] = None) -> str:
    rows = _rows(conn, status, since, q)
    if limit:
        rows = rows[:limit]
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(merger.CSV_HEADERS)
    for r in rows:
        rec = rows_to_json(r)
        vals = merger.export_columns(rec)
        writer.writerow(vals)
    return "\ufeff" + buf.getvalue()
