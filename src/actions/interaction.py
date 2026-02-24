"""
Interaction Actions
页面交互 Actions
"""

from typing import Any, Optional

from .base import ActionConfig, ActionResult, BaseAction


class ClickAction(BaseAction):
    """点击元素"""

    def __init__(
        self,
        selector: str,
        timeout_ms: int = 5000,
        button: str = "left",
        click_count: int = 1,
    ):
        super().__init__(
            ActionConfig(
                name="click",
                timeout_ms=timeout_ms,
            )
        )
        self.selector = selector
        self.button = button
        self.click_count = click_count

    async def _run(self, page: Any, context: dict) -> ActionResult:
        element = await page.wait_for_selector(self.selector, timeout=self.config.timeout_ms)
        await element.click(button=self.button, click_count=self.click_count)
        return ActionResult(status="success")


class FillAction(BaseAction):
    """填充输入框"""

    def __init__(
        self,
        selector: str,
        value: str,
        timeout_ms: int = 5000,
        clear_first: bool = True,
    ):
        super().__init__(
            ActionConfig(
                name="fill",
                timeout_ms=timeout_ms,
            )
        )
        self.selector = selector
        self.value = value
        self.clear_first = clear_first

    async def _run(self, page: Any, context: dict) -> ActionResult:
        element = await page.wait_for_selector(self.selector, timeout=self.config.timeout_ms)

        if self.clear_first:
            await element.fill("")
        await element.fill(self.value)

        return ActionResult(status="success", data={"value": self.value})


class TypeAction(BaseAction):
    """模拟打字（逐字符）"""

    def __init__(
        self,
        selector: str,
        value: str,
        delay_ms: int = 50,
        timeout_ms: int = 5000,
    ):
        super().__init__(
            ActionConfig(
                name="type",
                timeout_ms=timeout_ms,
            )
        )
        self.selector = selector
        self.value = value
        self.delay_ms = delay_ms

    async def _run(self, page: Any, context: dict) -> ActionResult:
        element = await page.wait_for_selector(self.selector, timeout=self.config.timeout_ms)
        await element.type(self.value, delay=self.delay_ms)
        return ActionResult(status="success")


class SelectAction(BaseAction):
    """选择下拉选项"""

    def __init__(
        self,
        selector: str,
        value: str,
        timeout_ms: int = 5000,
    ):
        super().__init__(
            ActionConfig(
                name="select",
                timeout_ms=timeout_ms,
            )
        )
        self.selector = selector
        self.value = value

    async def _run(self, page: Any, context: dict) -> ActionResult:
        element = await page.wait_for_selector(self.selector, timeout=self.config.timeout_ms)
        await element.select_option(value=self.value)
        return ActionResult(status="success")


class HoverAction(BaseAction):
    """悬停在元素上"""

    def __init__(
        self,
        selector: str,
        timeout_ms: int = 5000,
    ):
        super().__init__(
            ActionConfig(
                name="hover",
                timeout_ms=timeout_ms,
            )
        )
        self.selector = selector

    async def _run(self, page: Any, context: dict) -> ActionResult:
        element = await page.wait_for_selector(self.selector, timeout=self.config.timeout_ms)
        await element.hover()
        return ActionResult(status="success")


class PressKeyAction(BaseAction):
    """按键"""

    def __init__(self, key: str):
        super().__init__(ActionConfig(name="press_key"))
        self.key = key

    async def _run(self, page: Any, context: dict) -> ActionResult:
        await page.keyboard.press(self.key)
        return ActionResult(status="success")


class ScreenshotAction(BaseAction):
    """截图"""

    def __init__(
        self,
        path: Optional[str] = None,
        full_page: bool = False,
    ):
        super().__init__(ActionConfig(name="screenshot", screenshot_on_error=False))
        self.path = path
        self.full_page = full_page

    async def _run(self, page: Any, context: dict) -> ActionResult:
        screenshot = await page.screenshot(
            path=self.path,
            full_page=self.full_page,
        )
        return ActionResult(status="success", screenshot=screenshot)
