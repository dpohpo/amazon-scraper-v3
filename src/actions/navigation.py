"""
Navigation Actions
导航相关 Actions
"""

from typing import Any, Optional

from .base import ActionConfig, ActionResult, BaseAction


class NavigateAction(BaseAction):
    """导航到 URL"""

    def __init__(
        self,
        url: str,
        wait_until: str = "load",
        timeout_ms: int = 30000,
    ):
        super().__init__(
            ActionConfig(
                name="navigate",
                timeout_ms=timeout_ms,
            )
        )
        self.url = url
        self.wait_until = wait_until

    async def _run(self, page: Any, context: dict) -> ActionResult:
        await page.goto(
            self.url,
            wait_until=self.wait_until,
            timeout=self.config.timeout_ms,
        )
        return ActionResult(status="success", data={"url": self.url})


class WaitForSelectorAction(BaseAction):
    """等待选择器出现"""

    def __init__(
        self,
        selector: str,
        timeout_ms: int = 5000,
        state: str = "attached",  # attached, visible, hidden
    ):
        super().__init__(
            ActionConfig(
                name="wait_for_selector",
                timeout_ms=timeout_ms,
            )
        )
        self.selector = selector
        self.state = state

    async def _run(self, page: Any, context: dict) -> ActionResult:
        await page.wait_for_selector(
            self.selector,
            timeout=self.config.timeout_ms,
            state=self.state,
        )
        return ActionResult(status="success")


class WaitForTextAction(BaseAction):
    """等待文本出现"""

    def __init__(
        self,
        text: str,
        timeout_ms: int = 5000,
    ):
        super().__init__(
            ActionConfig(
                name="wait_for_text",
                timeout_ms=timeout_ms,
            )
        )
        self.text = text

    async def _run(self, page: Any, context: dict) -> ActionResult:
        await page.wait_for_function(
            f"() => document.body.innerText.includes({repr(self.text)})",
            timeout=self.config.timeout_ms,
        )
        return ActionResult(status="success")


class ScrollAction(BaseAction):
    """滚动页面"""

    def __init__(
        self,
        direction: str = "down",
        amount: int = 500,
        iterations: int = 1,
    ):
        super().__init__(ActionConfig(name="scroll"))
        self.direction = direction
        self.amount = amount
        self.iterations = iterations

    async def _run(self, page: Any, context: dict) -> ActionResult:
        for _ in range(self.iterations):
            if self.direction == "down":
                await page.evaluate(f"window.scrollBy(0, {self.amount})")
            elif self.direction == "up":
                await page.evaluate(f"window.scrollBy(0, -{self.amount})")
            elif self.direction == "top":
                await page.evaluate("window.scrollTo(0, 0)")
            elif self.direction == "bottom":
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

        return ActionResult(status="success")


class WaitForLoadAction(BaseAction):
    """等待页面加载完成"""

    def __init__(self, timeout_ms: int = 30000):
        super().__init__(
            ActionConfig(
                name="wait_for_load",
                timeout_ms=timeout_ms,
            )
        )

    async def _run(self, page: Any, context: dict) -> ActionResult:
        await page.wait_for_load_state("networkidle", timeout=self.config.timeout_ms)
        return ActionResult(status="success")
