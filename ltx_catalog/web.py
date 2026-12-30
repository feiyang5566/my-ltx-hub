"""FastAPI 查询接口 + Web 管理界面。"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Optional

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from . import db, export, links
from .api import GateRequired
from .config import Settings
from .sync import SyncEngine, stats_snapshot

STATIC = Path(__file__).parent / "static" / "index.html"


class JobState:
    def __init__(self):
        self.lock = threading.Lock()
        self.running: Optional[dict] = None
        self.last: Optional[dict] = None

    def snapshot(self) -> dict:
        with self.lock:
            return {"running": self.running, "last": self.last}


_job = JobState()


def _run_job(kind: str, max_items: Optional[int], settings: Settings) -> None:
    def progress(stats: dict, code: str) -> None:
        with _job.lock:
            if _job.running is not None:
                _job.running["processed"] = stats.get("processed", 0)
                _job.running["new"] = stats.get("new", 0)
                _job.running["updated"] = stats.get("updated", 0)
                _job.running["failed"] = stats.get("failed", 0)
                _job.running["code"] = code

    try:
        res = SyncEngine(settings).run(kind, max_items=max_items, progress=progress)
        with _job.lock:
            _job.last = {"kind": kind, "status": "ok", "finished_at": db.now_iso(), "result": res}
    except Exception as e:
        with _job.lock:
            _job.last = {"kind": kind, "status": "error", "finished_at": db.now_iso(), "error": repr(e)}
    finally:
        with _job.lock:
            _job.running = None


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="LTX Catalog", version="1.0.0")
    app.state.settings = settings

    def conn():
        return db.connect(settings.db_path)

    @app.get("/", response_class=HTMLResponse)
    def index():
        if STATIC.exists():
            return FileResponse(STATIC)
        return HTMLResponse("<h1>LTX Catalog</h1><p>static/index.html 缺失</p>")

    @app.get("/api/stats")
    def stats():
        return stats_snapshot(settings.db_path)

    @app.get("/api/movies")
    def movies(q: Optional[str] = None, status: Optional[str] = None,
               sort: str = Query("score", pattern="^(score|date|code|added_at)$"),
               order: str = Query("desc", pattern="^(asc|desc)$"),
               limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
        c = conn()
        try:
            where = ["1=1"]
            args: list = []
            if q:
                like = f"%{q}%"
                where.append("(code LIKE ? OR title LIKE ? OR title_zh LIKE ? OR actors_json LIKE ? OR maker LIKE ?)")
                args += [like, like, like, like, like]
            if status == "ok":
                where.append("pending=0")
            elif status == "pending":
                where.append("pending=1")
            base = f"FROM movies WHERE {' AND '.join(where)}"
            total = c.execute(f"SELECT count(*) {base}", args).fetchone()[0]
            rows = c.execute(
                f"SELECT * {base} ORDER BY {sort} {order} NULLS LAST, code LIMIT ? OFFSET ?",
                (*args, limit, offset)).fetchall()
            return {"total": total, "limit": limit, "offset": offset,
                    "items": [export.rows_to_json(r) for r in rows]}
        finally:
            c.close()

    @app.get("/api/movies/{code}")
    def movie(code: str):
        c = conn()
        try:
            r = c.execute("SELECT * FROM movies WHERE code=?", (code.strip().upper(),)).fetchone()
            if not r:
                raise HTTPException(404, "not found")
            out = export.rows_to_json(r)
            out["raw"] = json.loads(r["raw_json"]) if r["raw_json"] else None
            out["content_hash"] = r["content_hash"]
            out["movie_url"] = r["movie_url"]
            return out
        finally:
            c.close()

    @app.get("/api/changes")
    def changes(limit: int = Query(50, ge=1, le=500), code: Optional[str] = None):
        c = conn()
        try:
            if code:
                rows = c.execute("SELECT * FROM movie_changes WHERE code=? ORDER BY id DESC LIMIT ?",
                                 (code.strip().upper(), limit)).fetchall()
            else:
                rows = c.execute("SELECT * FROM movie_changes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return {"items": [dict(r) for r in rows]}
        finally:
            c.close()

    @app.get("/api/queue")
    def queue(status: Optional[str] = None, limit: int = Query(100, ge=1, le=1000)):
        c = conn()
        try:
            where = "WHERE status=?" if status else ""
            args = (status, limit) if status else (limit,)
            rows = c.execute(f"SELECT * FROM crawl_queue {where} ORDER BY updated_at DESC LIMIT ?", args).fetchall()
            counts = {r[0]: r[1] for r in c.execute("SELECT status, count(*) FROM crawl_queue GROUP BY status")}
            return {"counts": counts, "items": [dict(r) for r in rows]}
        finally:
            c.close()

    @app.post("/api/queue/retry")
    def queue_retry():
        c = conn()
        try:
            n = c.execute("UPDATE crawl_queue SET status='pending', attempts=0, next_retry_at=NULL, "
                          "updated_at=? WHERE status IN ('failed','retry')", (db.now_iso(),)).rowcount
            c.commit()
            return {"reset": n}
        finally:
            c.close()

    @app.post("/api/sync")
    def start_sync(kind: str = Query("incremental", pattern="^(full|incremental|queue|api)$"),
                   max_items: Optional[int] = Query(None, ge=0)):
        with _job.lock:
            if _job.running is not None:
                return JSONResponse({"error": "sync already running", "running": _job.running}, status_code=409)
            _job.running = {"kind": kind, "started_at": db.now_iso(), "processed": 0}
        t = threading.Thread(target=_run_job, args=(kind, max_items, settings), daemon=True)
        t.start()
        return {"started": kind, "max_items": max_items}

    @app.get("/api/sync/status")
    def sync_status():
        return _job.snapshot()

    @app.get("/api/export")
    def export_data(format: str = Query("json", pattern="^(json|csv)$"),
                    status: Optional[str] = None, since: Optional[str] = None,
                    q: Optional[str] = None, limit: Optional[int] = None):
        c = conn()
        try:
            if format == "csv":
                text = export.export_csv_text(c, status, since, q, limit)
                return Response(text, media_type="text/csv; charset=utf-8",
                                headers={"Content-Disposition": "attachment; filename=ltx_movies.csv"})
            data = export.export_json(c, status, since, q, limit)
            return JSONResponse(data)
        finally:
            c.close()

    @app.get("/api/links")
    def get_links(code: str = Query(..., min_length=1)):
        c = conn()
        try:
            code_u = code.strip().upper()
            row = c.execute("SELECT * FROM movies WHERE code=?", (code_u,)).fetchone()
            if not row:
                raise HTTPException(404, "not found")
            return {"code": code_u, "resources": links.resource_list(row),
                    "links": links.stored_links(c, code_u), "quota": links.get_quota(c)}
        finally:
            c.close()

    @app.post("/api/links/claim")
    def claim_links(payload: Optional[dict] = Body(None), code: Optional[str] = None,
                    limit: int = Query(20, ge=0, le=500)):
        codes: list[str] = []
        if payload and isinstance(payload.get("codes"), list):
            codes = [str(x).strip().upper() for x in payload["codes"] if str(x).strip()]
        if code:
            codes.append(code.strip().upper())
        c = conn()
        try:
            if not codes and limit > 0:
                q = links.get_quota(c)
                if q is not None and int(q.get("remaining") or 0) <= 0:
                    return JSONResponse({"error": "站点每日领取配额已用完", "quota": q,
                                         "code": "quota_exhausted"}, status_code=429)
                codes = [r[0] for r in c.execute(
                    "SELECT m.code FROM movies m WHERE m.has_link=1 AND NOT EXISTS "
                    "(SELECT 1 FROM movie_links l WHERE l.code=m.code) "
                    "ORDER BY m.score DESC, m.code LIMIT ?", (limit,)).fetchall()]
            if not codes:
                return JSONResponse({"error": "no codes to claim"}, status_code=400)
            claimer = links.Claimer(settings, c)
            if len(codes) == 1:
                res = claimer.claim_code(codes[0])
            else:
                res = claimer.claim_many(codes[:max(limit, 1)] if limit else codes)
            res["quota"] = links.get_quota(c)
            return res
        except GateRequired as e:
            return JSONResponse({"error": str(e), "code": "gate_required"}, status_code=403)
        finally:
            c.close()

    return app


def serve(settings: Settings, host: str = "0.0.0.0", port: int = 8000) -> None:
    import uvicorn
    app = create_app(settings)
    uvicorn.run(app, host=host, port=port, log_level="info")


def auto_sync_loop(settings: Settings, stop: threading.Event) -> None:
    """后台每日增量（简单线程；容器内可关掉改用外部调度）。"""
    if settings.auto_sync_interval <= 0:
        return
    while not stop.is_set():
        stop.wait(settings.auto_sync_interval)
        if stop.is_set():
            break
        try:
            SyncEngine(settings).run("incremental")
        except Exception as e:
            print(f"[auto-sync] failed: {e!r}")
