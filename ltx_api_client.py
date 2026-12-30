"""ltx_api_client.py — LTXLIB 加密 API 传输层（Python 实现，来源：core-33XQJBe8.js 协议逆向）

协议（已在站点 bundle 中确认）：
  1. POST /api/crypto/session  {v:1, publicKey: b64url(ECDH P-256 uncompressed point 65B)}
     → {v:1, sid, expiresAt(ms), publicKey, salt(32B), capabilities:{transportFormats, catalogResponseModes}}
  2. shared = ECDH-P256(priv, server pub)  = 32B
     key    = HKDF-SHA256(salt=server salt, info="ltx-api-response-v1:"+sid, len 32)
  3. 每次请求：随机 rid = b64url(16B)，headers:
        X-LTX-Session: sid
        X-LTX-Request: rid
        X-LTX-Accept-Format: bin-v2        (仅 /api/items, /api/items/query, /api/items/batch, /api/lists*)
  4. 响应 content-type:
        application/vnd.ltx.encrypted+bin  → bin-v2:
            [0]=2, [1]=flags(0=identity,1=gzip), [2:14]=IV(12),
            [14:16]=u16be sidLen, [16:18]=u16be ridLen, [18:18+sl]=sid, [..+rl]=rid, rest=AES-GCM 密文(含 16B tag)
        application/vnd.ltx.encrypted+json → {v:1,sid,rid,encoding,iv(b64url),body(b64url)}
     AAD = TextEncoder(JSON.stringify(["ltx-api-response-v1", sid, rid, METHOD, pathname+search, status, encoding]))
     encoding ∈ "identity" | "gzip"
  5. 状态 428 + reason=cryptoSession → 重新建会话重试一次
     状态 403 + reason=verify + sitekey → 人机验证门（Cloudflare Turnstile），必须由真实浏览器人工通过后复用其 cookie

本模块不做任何验证码绕过：检测到 verify 门时抛出 GateRequired，提示在浏览器中人工通过后导入 cookie。
"""
from __future__ import annotations

import base64
import gzip
import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

DEFAULT_BASE = "https://ltxlib.dpdns.org"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
PREFIX = "ltx-api-response-v1"

BIN_V2_PATHS = ("/api/items", "/api/items/query", "/api/items/batch", "/api/lists")


def b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def ub64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class GateRequired(RuntimeError):
    """站点返回 reason=verify：需要真人通过 Turnstile 后才能继续。"""

    def __init__(self, status: int, sitekey: Optional[str], payload: Any = None):
        self.status = status
        self.sitekey = sitekey
        self.payload = payload
        super().__init__(
            f"站点要求人机验证 (HTTP {status}, sitekey={sitekey}). "
            "请在真实浏览器打开站点、人工完成验证，然后把该浏览器的 cookie 导入本客户端。"
        )


class RateLimited(RuntimeError):
    def __init__(self, status: int, retry_after: Optional[str], payload: Any):
        self.status = status
        self.retry_after = retry_after
        self.payload = payload
        super().__init__(f"站点限流 HTTP {status} retry-after={retry_after}")


class ApiError(RuntimeError):
    def __init__(self, status: int, payload: Any):
        self.status = status
        self.payload = payload
        super().__init__(f"API 错误 HTTP {status}: {payload}")


@dataclass
class Session:
    sid: str
    key: bytes
    expires_at: int
    capabilities: dict = field(default_factory=dict)

    def valid(self, margin_ms: int = 15_000) -> bool:
        return time.time() * 1000 < (self.expires_at - margin_ms)


def load_cookie_header(path: str) -> Optional[str]:
    """支持三种格式：'name=value; name2=value2' 的纯文本、Netscape cookies.txt、Playwright storage_state JSON。"""
    if not path or not os.path.exists(path):
        return None
    text = open(path, "r", encoding="utf-8").read().strip()
    if not text:
        return None
    if text.startswith("{"):
        state = json.loads(text)
        parts = []
        for c in state.get("cookies", []):
            parts.append(f"{c['name']}={c['value']}")
        return "; ".join(parts) or None
    if "\t" in text and not text.startswith("#"):
        parts = []
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            cols = line.split("\t")
            if len(cols) >= 7:
                parts.append(f"{cols[5]}={cols[6]}")
        return "; ".join(parts) or None
    return text


class LtxApiClient:
    def __init__(self, base: str = DEFAULT_BASE, cookie_header: Optional[str] = None,
                 timeout: float = 30.0):
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.http = requests.Session()
        headers = {"User-Agent": UA, "Accept": "*/*", "Origin": self.base,
                   "Referer": self.base + "/"}
        if cookie_header:
            headers["Cookie"] = cookie_header
        self.http.headers.update(headers)
        self.session: Optional[Session] = None

    # ---- 会话协商 -------------------------------------------------------
    def _negotiate(self) -> Session:
        priv = ec.generate_private_key(ec.SECP256R1())
        pub = priv.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        r = self.http.post(self.base + "/api/crypto/session",
                           json={"v": 1, "publicKey": b64u(pub)},
                           timeout=self.timeout)
        if r.status_code != 200:
            self._raise_for_status(r, body_json=self._safe_json(r))
        data = r.json()
        if data.get("v") != 1 or not isinstance(data.get("sid"), str) or \
           not isinstance(data.get("publicKey"), str) or not isinstance(data.get("salt"), str):
            raise ApiError(r.status_code, data)
        peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ub64(data["publicKey"]))
        shared = priv.exchange(ec.ECDH(), peer)
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=ub64(data["salt"]),
                   info=(PREFIX + ":" + data["sid"]).encode()).derive(shared)
        ses = Session(sid=data["sid"], key=key, expires_at=int(data.get("expiresAt", 0)),
                      capabilities=data.get("capabilities") or {})
        self.session = ses
        return ses

    @staticmethod
    def _safe_json(r: requests.Response):
        try:
            return r.json()
        except Exception:
            return r.text[:500]

    def _raise_for_status(self, r: requests.Response, body_json: Any):
        payload = body_json if body_json is not None else r.text[:500]
        reason = payload.get("reason") if isinstance(payload, dict) else None
        if r.status_code == 429 or reason == "rate":
            raise RateLimited(r.status_code, r.headers.get("Retry-After"), payload)
        if reason == "verify":
            raise GateRequired(r.status_code,
                               payload.get("sitekey") if isinstance(payload, dict) else None,
                               payload)
        if isinstance(payload, dict) and payload.get("reason") == "cryptoSession":
            return  # 由调用方重建会话
        raise ApiError(r.status_code, payload)

    # ---- 加密调用 -------------------------------------------------------
    def _decode_bin_v2(self, content: bytes, sid: str, rid: str, method: str, path: str,
                       status: int) -> dict:
        if len(content) < 18 or content[0] != 2:
            raise ApiError(status, f"bad bin-v2 header: {content[:16]!r}")
        flags = content[1]
        if flags not in (0, 1):
            raise ApiError(status, f"unknown flags: {flags}")
        encoding = "gzip" if flags == 1 else "identity"
        iv = content[2:14]
        sl = int.from_bytes(content[14:16], "big")
        rl = int.from_bytes(content[16:18], "big")
        if not (1 <= sl <= 128 and 16 <= rl <= 128):
            raise ApiError(status, f"bad lengths sl={sl} rl={rl}")
        rsid = content[18:18 + sl].decode()
        rrid = content[18 + sl:18 + sl + rl].decode()
        if rsid != sid or rrid != rid:
            raise ApiError(status, f"session/request mismatch {rsid}/{rrid}")
        ct = content[18 + sl + rl:]
        aad = json.dumps([PREFIX, sid, rid, method.upper(), path, status, encoding]).encode()
        pt = AESGCM(self.session.key).decrypt(iv, ct, aad)
        if encoding == "gzip":
            pt = gzip.decompress(pt)
        return json.loads(pt)

    def _decode_json_envelope(self, payload: dict, sid: str, rid: str, method: str, path: str,
                              status: int) -> dict:
        encoding = payload.get("encoding")
        if payload.get("sid") != sid or payload.get("rid") != rid:
            raise ApiError(status, "envelope sid/rid mismatch")
        aad = json.dumps([PREFIX, sid, rid, method.upper(), path, status, encoding]).encode()
        pt = AESGCM(self.session.key).decrypt(ub64(payload["iv"]), ub64(payload["body"]), aad)
        if encoding == "gzip":
            pt = gzip.decompress(pt)
        return json.loads(pt)

    def call(self, method: str, path: str, body: Any = None, op: Optional[str] = None) -> Any:
        """path 含查询串；返回解密后的 JSON。428 自动重建会话重试一次。"""
        last_exc: Optional[Exception] = None
        for attempt in range(2):
            if self.session is None or not self.session.valid():
                self._negotiate()
            ses = self.session
            rid = b64u(os.urandom(16))
            headers = {"X-LTX-Session": ses.sid, "X-LTX-Request": rid}
            if path.split("?")[0].startswith(BIN_V2_PATHS) and \
               "bin-v2" in (ses.capabilities.get("transportFormats") or []):
                headers["X-LTX-Accept-Format"] = "bin-v2"
            if op:
                headers["X-LTX-Op"] = op
            data = None
            if body is not None:
                headers["Content-Type"] = "application/json"
                data = json.dumps(body)
            r = self.http.request(method, self.base + path, headers=headers, data=data,
                                  timeout=self.timeout)
            ctype = (r.headers.get("content-type") or "").split(";")[0].strip()
            if ctype == "application/vnd.ltx.encrypted+bin":
                return self._decode_bin_v2(r.content, ses.sid, rid, method, path, r.status_code)
            if ctype == "application/vnd.ltx.encrypted+json":
                return self._decode_json_envelope(r.json(), ses.sid, rid, method, path, r.status_code)
            if r.status_code in (204, 205) or not r.ok:
                j = self._safe_json(r)
                if r.status_code == 428 and isinstance(j, dict) and j.get("reason") == "cryptoSession":
                    self.session = None
                    last_exc = ApiError(r.status_code, j)
                    continue
                self._raise_for_status(r, j)
            raise ApiError(r.status_code, f"未加密的意外响应: {ctype} {r.text[:200]}")
        raise last_exc or ApiError(428, "crypto session failed")

    # ---- 高层接口 -------------------------------------------------------
    def list_items(self, limit: int = 60, offset: int = 0, snapshot: Optional[str] = None,
                   metadata: bool = True, response_mode: str = "full", **filters) -> dict:
        """POST /api/items/query —— 与前端 gu()/vu() 完全一致的查询体结构。"""
        body = {"metadata": metadata, "limit": limit, "offset": offset,
                "responseMode": response_mode, "sort": {"field": "score", "dir": "desc"}}
        body.update(filters)
        if snapshot:
            body["snapshot"] = snapshot
        return self.call("POST", "/api/items/query", body=body, op="page")

    def iterate_items(self, limit: int = 60, max_pages: Optional[int] = None,
                      metadata: bool = True, **filters) -> Iterable[dict]:
        """按 snapshot + offset 翻页，直到 total 或空页。返回每个响应对象。"""
        snapshot: Optional[str] = None
        offset = 0
        pages = 0
        while True:
            page = self.list_items(limit=limit, offset=offset, snapshot=snapshot,
                                   metadata=metadata, **filters)
            if snapshot is None:
                snapshot = page.get("snapshot")
            yield page
            items = page.get("items") or []
            offset += len(items)
            pages += 1
            total = page.get("total") or page.get("catalogTotal") or 0
            if not items or len(items) < limit or offset >= total:
                break
            if max_pages is not None and pages >= max_pages:
                break


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--cookie-file", default=None)
    ap.add_argument("--path", default="/api/items/query")
    ap.add_argument("--limit", type=int, default=3)
    args = ap.parse_args()
    cookie = load_cookie_header(args.cookie_file) if args.cookie_file else None
    c = LtxApiClient(cookie_header=cookie)
    try:
        if args.path == "/api/items/query":
            data = c.list_items(limit=args.limit, offset=0)
        else:
            data = c.call("GET", args.path)
        print(json.dumps(data, ensure_ascii=False)[:2000])
    except GateRequired as e:
        print("GATE:", e, json.dumps(e.payload, ensure_ascii=False))
    except (ApiError, RateLimited) as e:
        print("ERR:", e)
