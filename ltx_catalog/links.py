"""磁力 / ed2k 资源链接领取（站点公开接口 POST /api/resources/claim）。

站点行为（2026-12-30 用真实浏览器会话实测）：
- /api/items/query 返回的 resources 只有资源元数据 id/name/type/size（没有下载链接）；
- 下载链接需 POST /api/resources/claim，body {"items":[{"code":"X"}]} 或
  {"items":[{"code":"X","resourceId":"res:..."}]}，响应 results[{code,resourceId,link}]、
  quota{tier,used,limit,remaining,day,resetAt,...}、newlyClaimed[]、releaseToken；
- 同一 code 当天重复领取或追加其它 resourceId 不额外计配额（按 code 计费）；
- 配额用尽返回 HTTP 429，payload.reason = dailyQuotaExceeded。

本模块只调用上述公开接口并按站点配额领取，不做任何绕过、不并发轰炸。
"""
from __future__ import annotations

import json
import time
from typing import Iterable, Optional

from . import db
from .api import ApiError, GateRequired, LtxApiClient, RateLimited, load_cookie_header
from .config import Settings


class QuotaExceeded(RuntimeError):
    def __init__(self, quota: Optional[dict] = None):
        self.quota = quota
        super().__init__("站点每日领取配额已用完")


def resource_list(row) -> list[dict]:
    """从 movies 行推出候选资源（resources_json 优先，回退 raw.resources / linkId）。"""
    src = []
    try:
        src = json.loads(row["resources_json"] or "[]") if "resources_json" in row.keys() else []
    except Exception:
        src = []
    if not src:
        raw = {}
        try:
            raw = json.loads(row["raw_json"] or "{}")
        except Exception:
            raw = {}
        src = raw.get("resources") or []
    out, seen = [], set()
    for r in src:
        if not isinstance(r, dict):
            continue
        rid = r.get("id") or r.get("resourceId")
        if not rid or rid in seen:
            continue
        seen.add(rid)
        out.append({"resourceId": rid, "name": r.get("name"),
                    "type": r.get("type"), "size": r.get("size")})
    if not out and row["link_id"]:
        out.append({"resourceId": row["link_id"], "name": row["link_name"],
                    "type": row["link_type"], "size": row["size"]})
    return out


def _link_type(link: str) -> str:
    if link.startswith("magnet:"):
        return "magnet"
    if link.startswith("ed2k://"):
        return "ed2k"
    if link.startswith("http"):
        return "http"
    return "other"


def stored_links(conn, code: str) -> list[dict]:
    rows = conn.execute("SELECT * FROM movie_links WHERE code=? ORDER BY claimed_at, resource_id",
                        (code,)).fetchall()
    return [dict(r) for r in rows]


def get_quota(conn) -> Optional[dict]:
    r = conn.execute("SELECT value FROM sync_state WHERE key='claim_quota'").fetchone()
    if not r:
        return None
    try:
        return json.loads(r["value"])
    except Exception:
        return None


class Claimer:
    def __init__(self, settings: Settings, conn):
        self.settings = settings
        self.conn = conn
        cookie = load_cookie_header(settings.cookie_file)
        if not cookie:
            raise GateRequired(403, None, "缺少 cookie 文件：请先在浏览器通过站点人机验证并导出 cookie")
        self.client = LtxApiClient(settings.base_url, cookie, timeout=settings.timeout)
        self.quota: Optional[dict] = None

    # ---------- 配额 ----------
    def _save_quota(self, q: dict) -> None:
        if not isinstance(q, dict):
            return
        self.quota = dict(q)
        self.quota["fetched_at"] = db.now_iso()
        self.conn.execute(
            "INSERT INTO sync_state(key,value) VALUES('claim_quota',?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (json.dumps(self.quota, ensure_ascii=False),))
        self.conn.commit()

    # ---------- 底层调用 ----------
    def _claim(self, items: list[dict]) -> dict:
        try:
            r = self.client.call("POST", "/api/resources/claim", body={"items": items}, op="claim")
        except RateLimited as e:
            payload = e.payload if isinstance(e.payload, dict) else {}
            if isinstance(payload.get("quota"), dict):
                self._save_quota(payload["quota"])
            if payload.get("reason") == "rate":
                time.sleep(min(int(e.retry_after or 30) + 2, 120))
                r = self.client.call("POST", "/api/resources/claim", body={"items": items}, op="claim")
            else:
                raise QuotaExceeded(self.quota)
        if isinstance(r.get("quota"), dict):
            self._save_quota(r["quota"])
        return r

    # ---------- 存储 ----------
    def _store(self, code: str, results: list, resources: list[dict]) -> None:
        meta = {r["resourceId"]: r for r in resources}
        ts = db.now_iso()
        for x in results or []:
            link = x.get("link") if isinstance(x, dict) else None
            if not link:
                continue
            rid = x.get("resourceId") or ""
            m = meta.get(rid, {})
            self.conn.execute(
                "INSERT INTO movie_links(code, resource_id, link, link_type, size, name, claimed_at) "
                "VALUES(?,?,?,?,?,?,?) ON CONFLICT(code, resource_id) DO UPDATE SET "
                "link=excluded.link, link_type=excluded.link_type, size=excluded.size, "
                "name=excluded.name, claimed_at=excluded.claimed_at",
                (code, rid, link, m.get("type") or _link_type(link), m.get("size"), m.get("name"), ts))
        self.conn.commit()

    def _known_ids(self, code: str) -> set[str]:
        return {r[0] for r in self.conn.execute(
            "SELECT resource_id FROM movie_links WHERE code=?", (code,)).fetchall()}

    # ---------- 单个 code ----------
    def claim_code(self, code: str) -> dict:
        code = code.strip().upper()
        row = self.conn.execute("SELECT * FROM movies WHERE code=?", (code,)).fetchone()
        if not row:
            return {"code": code, "ok": False, "error": "本地库中无此 code"}
        resources = resource_list(row)
        out = {"code": code, "ok": False, "resources": resources, "links": [],
               "errors": [], "newly_claimed": []}
        try:
            r = self._claim([{"code": code}])
        except QuotaExceeded as e:
            return {**out, "error": str(e), "quota": get_quota(self.conn)}
        except ApiError as e:
            return {**out, "error": f"站点接口错误: {getattr(e, 'payload', e)}"}
        out["newly_claimed"] = r.get("newlyClaimed") or []
        results = r.get("results") or []
        self._store(code, results, resources)
        got = {x.get("resourceId") for x in results if isinstance(x, dict)}
        known = self._known_ids(code)
        for res in resources:
            rid = res["resourceId"]
            if not rid or rid in got or rid in known:
                continue
            try:
                r2 = self._claim([{"code": code, "resourceId": rid}])
            except QuotaExceeded as e:
                out["errors"].append(str(e))
                break
            except ApiError as e:
                out["errors"].append(f"{rid}: {getattr(e, 'payload', e)}")
                continue
            self._store(code, r2.get("results") or [], resources)
            got.add(rid)
            time.sleep(min(self.settings.delay, 1.0))
        out["links"] = stored_links(self.conn, code)
        out["quota"] = get_quota(self.conn)
        out["ok"] = bool(out["links"])
        if not out["ok"] and not out["errors"]:
            out["error"] = "站点未返回下载链接（该资源可能已失效或站点未收录）"
        return out

    # ---------- 批量 ----------
    def claim_many(self, codes: Iterable[str], progress=None) -> dict:
        stats = {"requested": 0, "ok": 0, "failed": 0, "stopped": None,
                 "quota": get_quota(self.conn)}
        for code in codes:
            q = get_quota(self.conn)
            if q is not None and int(q.get("remaining") or 0) <= 0:
                stats["stopped"] = "quota_exhausted"
                break
            stats["requested"] += 1
            try:
                res = self.claim_code(code)
            except GateRequired as e:
                stats["stopped"] = str(e)
                break
            except Exception as e:  # 网络错误等：记录并继续下一个
                stats["failed"] += 1
                stats["last_error"] = repr(e)
                continue
            if res.get("ok"):
                stats["ok"] += 1
            elif "配额" in (res.get("error") or "") or any("配额" in x for x in res.get("errors", [])):
                stats["failed"] += 0
                stats["stopped"] = "quota_exhausted"
                break
            else:
                stats["failed"] += 1
                stats["last_error"] = res.get("error")
            if progress:
                progress(stats, code)
            time.sleep(min(self.settings.delay, 1.0))
        stats["quota"] = get_quota(self.conn)
        return stats
