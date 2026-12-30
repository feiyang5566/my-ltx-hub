"""运行配置（环境变量覆盖）。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except Exception:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except Exception:
        return default


@dataclass
class Settings:
    base_url: str = field(default_factory=lambda: os.getenv("LTX_BASE_URL", "https://ltxlib.dpdns.org"))
    db_path: str = field(default_factory=lambda: os.getenv("LTX_DB", "data/ltx_catalog.sqlite"))
    # 礼貌参数：SSR 0.6s / API 0.8s
    delay: float = field(default_factory=lambda: _env_float("LTX_DELAY", 0.6))
    # 站点实测约 20 请求/分钟即 429，取 3.5s 留余量
    api_delay: float = field(default_factory=lambda: _env_float("LTX_API_DELAY", 3.5))
    timeout: float = field(default_factory=lambda: _env_float("LTX_TIMEOUT", 60.0))
    max_retries: int = field(default_factory=lambda: _env_int("LTX_MAX_RETRIES", 5))
    # 旧条目重抓周期（天）
    refresh_days: float = field(default_factory=lambda: _env_float("LTX_REFRESH_DAYS", 7.0))
    cookie_file: str = field(default_factory=lambda: os.getenv("LTX_COOKIE_FILE", "data/ltx_cookies.txt"))
    # 单次运行最多处理多少条队列（0 = 不限制）
    max_items_per_run: int = field(default_factory=lambda: _env_int("LTX_MAX_ITEMS_PER_RUN", 0))
    api_page_size: int = field(default_factory=lambda: _env_int("LTX_API_PAGE_SIZE", 60))
    web_title: str = field(default_factory=lambda: os.getenv("LTX_WEB_TITLE", "LTX Catalog"))
    # 每日自动增量（秒）；0 关闭
    auto_sync_interval: int = field(default_factory=lambda: _env_int("LTX_AUTO_SYNC_INTERVAL", 86400))

    @property
    def refresh_seconds(self) -> float:
        return self.refresh_days * 86400.0
