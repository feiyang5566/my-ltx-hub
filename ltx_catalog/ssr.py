"""路径 A：公开 SSR 采集（首页首包 / sitemap / 详情页 __LTX_INIT__）。"""
from __future__ import annotations

import json
import re
from typing import Optional

import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
INIT_RE = re.compile(r'<script type="application/json" id="__LTX_INIT__">(.*?)</script>', re.S)
MOVIE_LOC_RE = re.compile(r"<loc>https://ltxlib\.dpdns\.org/movie/([^<]+)</loc>")


class SsrClient:
    def __init__(self, base_url: str, timeout: float = 60.0):
        self.base = base_url.rstrip("/")
        self.timeout = timeout
        self.http = requests.Session()
        self.http.headers.update({"User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
                                  "Accept-Language": "zh-CN,zh;q=0.9", "Referer": self.base + "/"})

    def state(self, path: str) -> Optional[dict]:
        r = self.http.get(self.base + path, timeout=self.timeout)
        if r.status_code != 200:
            raise RuntimeError(f"GET {path} -> HTTP {r.status_code}")
        m = INIT_RE.search(r.text)
        if not m:
            return None
        return json.loads(m.group(1))

    def home_state(self) -> dict:
        st = self.state("/")
        if not st:
            raise RuntimeError("首页未返回 __LTX_INIT__（站点结构可能已变更）")
        return st

    def detail_item(self, code: str) -> Optional[dict]:
        st = self.state(f"/movie/{code}")
        if not st:
            return None
        fp = st.get("firstPage") or {}
        items = fp.get("items") or []
        return items[0] if items else None

    def detail(self, code: str) -> tuple[Optional[dict], Optional[dict]]:
        """返回 (item, firstPage)。"""
        st = self.state(f"/movie/{code}")
        if not st:
            return None, None
        fp = st.get("firstPage") or {}
        items = fp.get("items") or []
        return (items[0] if items else None), fp

    def sitemap_codes(self) -> list[str]:
        r = self.http.get(self.base + "/sitemap.xml", timeout=max(self.timeout, 90))
        r.raise_for_status()
        codes = MOVIE_LOC_RE.findall(r.text)
        return sorted({c.strip().upper() for c in codes if c.strip()})
