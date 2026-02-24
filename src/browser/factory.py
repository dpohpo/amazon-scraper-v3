"""
Browser Factory
浏览器工厂 - 创建和管理浏览器实例
"""

import asyncio
from typing import Optional

from loguru import logger
from playwright.async_api import async_playwright

from .models import BrowserInstance, BrowserOptions, BrowserType
from .profiles import ProfileGenerator, default_generator


class BrowserFactory:
    """浏览器工厂"""

    def __init__(
        self,
        generator: ProfileGenerator = default_generator,
        default_type: BrowserType = BrowserType.CHROMIUM,
    ):
        self.generator = generator
        self.default_type = default_type
        self._playwright = None
        self._instances: list[BrowserInstance] = []

    async def start(self) -> None:
        """启动 Playwright"""
        if self._playwright is None:
            self._playwright = await async_playwright().start()
            logger.info("Browser factory started")

    async def stop(self) -> None:
        """停止所有浏览器实例"""
        for instance in self._instances:
            await instance.close()
        self._instances.clear()

        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
            logger.info("Browser factory stopped")

    async def create(
        self,
        options: Optional[BrowserOptions] = None,
        context_config: Optional[dict] = None,
        browser_type: Optional[BrowserType] = None,
        proxy: Optional[dict] = None,
    ) -> BrowserInstance:
        """创建浏览器实例"""
        if self._playwright is None:
            await self.start()

        options = options or BrowserOptions()
        browser_type = browser_type or self.default_type

        # 获取浏览器类型
        browser_launcher = getattr(self._playwright, browser_type.value)

        # 启动浏览器
        launch_options = {
            "headless": options.headless,
            "devtools": options.devtools,
        }

        # 添加代理配置
        if proxy or options.proxy:
            launch_options["proxy"] = proxy or options.proxy

        browser = await browser_launcher.launch(**launch_options)

        # 生成上下文配置
        if context_config:
            from .models import BrowserContext
            ctx_config = BrowserContext(**context_config)
        else:
            ctx_config = self.generator.generate_context()

        # 创建上下文
        context_options = {
            "user_agent": ctx_config.user_agent,
            "locale": ctx_config.locale,
            "timezone_id": ctx_config.timezone_id,
            "color_scheme": ctx_config.color_scheme,
        }

        if ctx_config.viewport:
            context_options["viewport"] = {
                "width": ctx_config.viewport.width,
                "height": ctx_config.viewport.height,
            }
            context_options["device_scale_factor"] = ctx_config.viewport.device_scale_factor
            context_options["is_mobile"] = ctx_config.viewport.is_mobile
            context_options["has_touch"] = ctx_config.viewport.has_touch

        context = await browser.new_context(**context_options)

        # 创建页面
        page = await context.new_page()

        instance = BrowserInstance(
            browser=browser,
            context=context,
            page=page,
            options=options,
            context_config=ctx_config,
        )

        self._instances.append(instance)

        logger.debug(
            f"Created browser instance: {browser_type.value}, "
            f"UA: {ctx_config.user_agent[:50]}..."
        )

        return instance

    async def create_for_amazon(
        self,
        domain: str = "us",
        proxy: Optional[dict] = None,
        headless: bool = True,
    ) -> BrowserInstance:
        """为 Amazon 爬取创建专用浏览器实例"""
        options = BrowserOptions(headless=headless)

        # 生成匹配域名的上下文
        ctx_config = self.generator.for_domain(domain)

        return await self.create(
            options=options,
            context_config=ctx_config.model_dump(),
            proxy=proxy,
        )

    async def create_batch(
        self,
        count: int,
        **kwargs,
    ) -> list[BrowserInstance]:
        """批量创建浏览器实例"""
        tasks = [self.create(**kwargs) for _ in range(count)]
        return await asyncio.gather(*tasks)

    def get_instance_count(self) -> int:
        """获取当前实例数量"""
        return len(self._instances)

    async def close_instance(self, instance: BrowserInstance) -> None:
        """关闭特定实例"""
        await instance.close()
        if instance in self._instances:
            self._instances.remove(instance)


# 全局工厂实例
_factory: Optional[BrowserFactory] = None


async def get_factory() -> BrowserFactory:
    """获取全局浏览器工厂"""
    global _factory
    if _factory is None:
        _factory = BrowserFactory()
        await _factory.start()
    return _factory


async def shutdown_factory() -> None:
    """关闭全局浏览器工厂"""
    global _factory
    if _factory:
        await _factory.stop()
        _factory = None
