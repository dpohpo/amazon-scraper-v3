"""
Browser Models
浏览器数据模型
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from pydantic import BaseModel


class BrowserType(str, Enum):
    """浏览器类型"""
    CHROMIUM = "chromium"
    FIREFOX = "firefox"
    WEBKIT = "webkit"


class Viewport(BaseModel):
    """视口配置"""
    width: int = 1920
    height: int = 1080
    device_scale_factor: float = 1.0
    is_mobile: bool = False
    has_touch: bool = False


class BrowserContext(BaseModel):
    """浏览器上下文配置"""
    user_agent: Optional[str] = None
    locale: str = "en-US"
    timezone_id: str = "America/New_York"
    viewport: Optional[Viewport] = None
    color_scheme: str = "light"  # light, dark, auto


class BrowserOptions(BaseModel):
    """浏览器启动选项"""
    headless: bool = True
    devtools: bool = False
    proxy: Optional[dict] = None
    downloads_path: Optional[str] = None


@dataclass
class BrowserInstance:
    """浏览器实例"""
    browser: object  # playwright.browser.Browser
    context: object  # playwright.browser.BrowserContext
    page: object  # playwright.page.Page
    options: BrowserOptions
    context_config: BrowserContext

    async def close(self) -> None:
        """关闭浏览器"""
        try:
            await self.page.close()
            await self.context.close()
            await self.browser.close()
        except Exception:
            pass
