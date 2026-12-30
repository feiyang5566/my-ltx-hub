"""路径 B：站点加密 API 传输层（ECDH P-256 + HKDF-SHA256 + AES-GCM，bin-v2 封装）。

协议来源：站点 bundle core-33XQJBe8.js（已用真实请求验证状态机：无会话 428 cryptoSession、
无 cookie 建会话 403 verify+sitekey）。不做验证码绕过；检测到 verify 门抛 GateRequired，
由用户本人在浏览器完成 Turnstile 后导入其 cookie（Cookie 文件）。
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

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
PREFIX = "ltx-api-response-v1"
BIN_V2_PATHS = ("/api/items", "/api/items/query", "/api/items/batch", "/api/lists")


def b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def ub64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class GateRequired(RuntimeError):
    def __init__(self, status: int, sitekey: Optional[str], payload: Any = None):
        self.status, self.sitekey, self.payload = status, sitekey, payload
        super().__init__(
            f"站点要求人机验证 HTTP {status} sitekey={sitekey}：请在真实浏览器通过后导入该浏览器 cookie")


class RateLimited(RuntimeError):
    def __init__(self, status: int, retry_after: Optional[str], payload: Any):
        self.status, self.retry_after, self.payload = status, retry_after, payload
        super().__init__(f"站点限流 HTTP {status} retry-after={retry_after}")


class ApiError(RuntimeError):
    def __init__(self, status: int, payload: Any):
        self.status, self.payload = status, payload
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
    """纯文本 'name=value; ...' / Netscape cookies.txt / Playwright storage_state JSON。"""
    if not path or not os.path.exists(path):
        return None
    text = open(path, "r", encoding="utf-8").read().strip()
    if not text:
        return None
    if text.startswith("{"):
        state = json.loads(text)
        return "; ".join(f"{c['name']}={c['value']}" for c in state.get("cookies", [])) or None
    if "\t" in text:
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


def cookie_jar(base_url: str, cookie_header: str) -> requests.cookies.RequestsCookieJar:
    """把 'name=value; ...' 拆进 requests cookie jar（这样服务端下发的 ltx_crypto 才能一起发送）。"""
    from urllib.parse import urlparse
    jar = requests.cookies.RequestsCookieJar()
    host = urlparse(base_url).hostname or ""
    for part in (cookie_header or "").split(";"):
        if "=" not in part:
            continue
        name, value = part.split("=", 1)
        name = name.strip()
        if not name:
            continue
        jar.set(name, value.strip(), domain=host, path="/")
    return jar


class LtxApiClient:
    def __init__(self, base_url: str, cookie_header: Optional[str] = None, timeout: float = 30.0):
        self.base = base_url.rstrip("/")
        self.timeout = timeout
        self.http = requests.Session()
        headers = {"User-Agent": UA, "Accept": "*/*", "Origin": self.base,
                   "Referer": self.base + "/"}
        if cookie_header:
            self.http.cookies = cookie_jar(self.base, cookie_header)
        self.http.headers.update(headers)
        self.session: Optional[Session] = None

    def _negotiate(self) -> Session:
        priv = ec.generate_private_key(ec.SECP256R1())
        pub = priv.public_key().public_bytes(serialization.Encoding.X962,
                                              serialization.PublicFormat.UncompressedPoint)
        r = self.http.post(self.base + "/api/crypto/session",
                           json={"v": 1, "publicKey": b64u(pub)}, timeout=self.timeout)
        if r.status_code != 200:
            j = self._safe_json(r)
            self._raise(r, j)
        data = r.json()
        peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ub64(data["publicKey"]))
        shared = priv.exchange(ec.ECDH(), peer)
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=ub64(data["salt"]),
                   info=(PREFIX + ":" + data["sid"]).encode()).derive(shared)
        self.session = Session(data["sid"], key, int(data.get("expiresAt", 0)),
                               data.get("capabilities") or {})
        return self.session

    @staticmethod
    def _safe_json(r: requests.Response):
        try:
            return r.json()
        except Exception:
            return r.text[:500]

    def _raise(self, r: requests.Response, payload: Any):
        reason = payload.get("reason") if isinstance(payload, dict) else None
        if r.status_code == 429 or reason == "rate":
            raise RateLimited(r.status_code, r.headers.get("Retry-After"), payload)
        if reason == "verify":
            raise GateRequired(r.status_code,
                               payload.get("sitekey") if isinstance(payload, dict) else None, payload)
        raise ApiError(r.status_code, payload)

    def _decode_bin_v2(self, content: bytes, sid: str, rid: str, method: str, path: str,
                       status: int) -> dict:
        if len(content) < 18 or content[0] != 2:
            raise ApiError(status, f"bad bin-v2 header: {content[:16]!r}")
        flags = content[1]
        encoding = "gzip" if flags == 1 else "identity"
        iv = content[2:14]
        sl = int.from_bytes(content[14:16], "big")
        rl = int.from_bytes(content[16:18], "big")
        rsid = content[18:18 + sl].decode()
        rrid = content[18 + sl:18 + sl + rl].decode()
        if rsid != sid or rrid != rid:
            raise ApiError(status, "session/request id mismatch")
        aad = json.dumps([PREFIX, sid, rid, method.upper(), path, status, encoding],
                         separators=(",", ":")).encode()
        pt = AESGCM(self.session.key).decrypt(iv, content[18 + sl + rl:], aad)
        if encoding == "gzip":
            pt = gzip.decompress(pt)
        return json.loads(pt)

    def _decode_json_env(self, payload: dict, sid: str, rid: str, method: str, path: str,
                         status: int) -> dict:
        if payload.get("sid") != sid or payload.get("rid") != rid:
            raise ApiError(status, "envelope sid/rid mismatch")
        encoding = payload.get("encoding")
        aad = json.dumps([PREFIX, sid, rid, method.upper(), path, status, encoding],
                         separators=(",", ":")).encode()
        pt = AESGCM(self.session.key).decrypt(ub64(payload["iv"]), ub64(payload["body"]), aad)
        if encoding == "gzip":
            pt = gzip.decompress(pt)
        return json.loads(pt)

    def call(self, method: str, path: str, body: Any = None, op: Optional[str] = None) -> Any:
        last: Optional[Exception] = None
        for _ in range(2):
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
                return self._decode_json_env(r.json(), ses.sid, rid, method, path, r.status_code)
            j = self._safe_json(r)
            if r.status_code == 428 and isinstance(j, dict) and j.get("reason") == "cryptoSession":
                self.session = None
                last = ApiError(r.status_code, j)
                continue
            if r.status_code >= 400 or r.status_code in (204, 205):
                self._raise(r, j)
            raise ApiError(r.status_code, f"unexpected response {ctype}")
        raise last or ApiError(428, "crypto session failed")

    def list_items(self, limit: int = 60, offset: int = 0, snapshot: Optional[str] = None,
                   metadata: bool = True, response_mode: str = "full", **filters) -> dict:
        body = {"metadata": metadata, "limit": limit, "offset": offset,
                "responseMode": response_mode, "sort": {"field": "score", "dir": "desc"}}
        body.update(filters)
        if snapshot:
            body["snapshot"] = snapshot
        return self.call("POST", "/api/items/query", body=body, op="page")

    def iterate_items(self, limit: int = 60, max_pages: Optional[int] = None,
                      metadata: bool = True, start_offset: int = 0,
                      snapshot: Optional[str] = None, on_page=None, **filters) -> Iterable[dict]:
        offset = start_offset
        pages = 0
        while True:
            page = None
            for attempt in range(6):
                try:
                    page = self.list_items(limit=limit, offset=offset, snapshot=snapshot,
                                           metadata=metadata, **filters)
                    break
                except RateLimited as e:
                    wait = int(e.retry_after or 60) + 2
                    time.sleep(min(wait, 120))
            if page is None:
                raise RateLimited(429, None, "多次遇到站点限流，已停止")
            if snapshot is None:
                snapshot = page.get("snapshot")
            if on_page:
                on_page(page, offset)
            yield page
            items = page.get("items") or []
            offset += len(items)
            pages += 1
            total = page.get("total") or page.get("catalogTotal") or 0
            if not items or len(items) < limit or offset >= total:
                break
            if max_pages is not None and pages >= max_pages:
                break
