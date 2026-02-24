"""
Browser Profiles
浏览器配置预设 - 用于模拟真实用户
"""

import random
from typing import Optional

from .models import BrowserContext, BrowserOptions, Viewport


# 用户代理池
USER_AGENTS = {
    "windows_chrome": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    ],
    "mac_chrome": [
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    ],
    "windows_firefox": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
    ],
    "mac_safari": [
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Safari/605.1.15",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2.1 Safari/605.1.15",
    ],
}

# 视口预设
VIEWPORTS = [
    Viewport(width=1920, height=1080),  # Full HD
    Viewport(width=1366, height=768),   # Laptop
    Viewport(width=1440, height=900),   # MacBook
    Viewport(width=1536, height=864),   # Common
    Viewport(width=2560, height=1440),  # 2K
    Viewport(width=3840, height=2160),  # 4K
]

# 语言和时区映射
LOCALE_TIMEZONE_MAP = {
    "en-US": "America/New_York",
    "zh-CN": "Asia/Shanghai",
    "ja-JP": "Asia/Tokyo",
    "en-GB": "Europe/London",
    "de-DE": "Europe/Berlin",
    "fr-FR": "Europe/Paris",
    "es-ES": "Europe/Madrid",
    "it-IT": "Europe/Rome",
    "ca-CA": "America/Toronto",
    "au-AU": "Australia/Sydney",
}


class ProfileGenerator:
    """配置文件生成器"""

    def __init__(
        self,
        random_user_agent: bool = True,
        random_viewport: bool = True,
        random_locale: bool = False,
    ):
        self.random_user_agent = random_user_agent
        self.random_viewport = random_viewport
        self.random_locale = random_locale

    def generate_context(
        self,
        user_agent: Optional[str] = None,
        locale: Optional[str] = None,
        viewport: Optional[Viewport] = None,
    ) -> BrowserContext:
        """生成浏览器上下文配置"""
        if user_agent is None and self.random_user_agent:
            user_agent = self._random_user_agent()

        if locale is None and self.random_locale:
            locale = random.choice(list(LOCALE_TIMEZONE_MAP.keys()))

        if viewport is None and self.random_viewport:
            viewport = self._random_viewport()

        timezone_id = LOCALE_TIMEZONE_MAP.get(locale, "America/New_York")

        return BrowserContext(
            user_agent=user_agent,
            locale=locale or "en-US",
            timezone_id=timezone_id,
            viewport=viewport,
        )

    def _random_user_agent(self) -> str:
        """随机选择用户代理"""
        pool_name = random.choice(list(USER_AGENTS.keys()))
        return random.choice(USER_AGENTS[pool_name])

    def _random_viewport(self) -> Viewport:
        """随机选择视口"""
        return random.choice(VIEWPORTS)

    @staticmethod
    def for_domain(domain: str) -> BrowserContext:
        """根据 Amazon 域名生成匹配的上下文"""
        locale_map = {
            "us": ("en-US", "America/New_York"),
            "cn": ("zh-CN", "Asia/Shanghai"),
            "jp": ("ja-JP", "Asia/Tokyo"),
            "uk": ("en-GB", "Europe/London"),
            "de": ("de-DE", "Europe/Berlin"),
        }

        locale, timezone = locale_map.get(domain, locale_map["us"])

        return BrowserContext(
            locale=locale,
            timezone_id=timezone,
            viewport=random.choice(VIEWPORTS),
        )


# 预设生成器实例
default_generator = ProfileGenerator()
