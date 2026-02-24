"""
Action Base
Action 基类 - 所有 Action 的基础接口
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel


class ActionStatus(str, Enum):
    """Action 执行状态"""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class ActionResult:
    """Action 执行结果"""
    status: ActionStatus
    data: Optional[Any] = None
    error: Optional[str] = None
    screenshot: Optional[bytes] = None
    page_dump: Optional[str] = None

    def is_success(self) -> bool:
        return self.status == ActionStatus.SUCCESS

    def is_failed(self) -> bool:
        return self.status == ActionStatus.FAILED


class ActionConfig(BaseModel):
    """Action 配置"""
    name: str
    timeout_ms: int = 60000
    retry_on_failure: bool = True
    max_retries: int = 2
    screenshot_on_error: bool = True
    dump_on_error: bool = True
    continue_on_error: bool = True


class BaseAction(ABC):
    """Action 基类"""

    def __init__(self, config: ActionConfig):
        self.config = config
        self._status = ActionStatus.PENDING
        self._retry_count = 0

    @property
    def status(self) -> ActionStatus:
        return self._status

    @property
    def name(self) -> str:
        return self.config.name

    async def execute(self, page: Any, context: Optional[dict] = None) -> ActionResult:
        """执行 Action"""
        self._status = ActionStatus.RUNNING
        context = context or {}

        for attempt in range(self.config.max_retries + 1):
            try:
                result = await self._run(page, context)
                self._status = ActionStatus.SUCCESS
                return result

            except Exception as e:
                self._retry_count = attempt

                if attempt < self.config.max_retries:
                    continue

                self._status = ActionStatus.FAILED
                error_msg = f"{self.__class__.__name__} failed: {e}"

                # 错误时截图
                screenshot = None
                if self.config.screenshot_on_error:
                    try:
                        screenshot = await page.screenshot(type="png")
                    except Exception:
                        pass

                # 错误时页面转储
                page_dump = None
                if self.config.dump_on_error:
                    try:
                        page_dump = await page.content()
                    except Exception:
                        pass

                return ActionResult(
                    status=ActionStatus.FAILED,
                    error=error_msg,
                    screenshot=screenshot,
                    page_dump=page_dump,
                )

        return ActionResult(status=ActionStatus.SKIPPED)

    @abstractmethod
    async def _run(self, page: Any, context: dict) -> ActionResult:
        """子类实现的执行逻辑"""
        pass

    def reset(self) -> None:
        """重置 Action 状态"""
        self._status = ActionStatus.PENDING
        self._retry_count = 0
