"""
Action Chain
Action 链 - 顺序或并行执行多个 Actions
"""

import asyncio
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from loguru import logger

from .base import ActionResult, ActionStatus, BaseAction


@dataclass
class ChainResult:
    """Action 链执行结果"""
    results: list[ActionResult] = field(default_factory=list)
    total: int = 0
    success: int = 0
    failed: int = 0
    skipped: int = 0

    @property
    def success_rate(self) -> float:
        if self.total == 0:
            return 0.0
        return self.success / self.total

    def add(self, result: ActionResult) -> None:
        """添加结果"""
        self.results.append(result)
        self.total += 1

        if result.status == ActionStatus.SUCCESS:
            self.success += 1
        elif result.status == ActionStatus.FAILED:
            self.failed += 1
        elif result.status == ActionStatus.SKIPPED:
            self.skipped += 1


class ActionChain:
    """Action 链"""

    def __init__(
        self,
        name: str = "action_chain",
        continue_on_error: bool = True,
        on_action_complete: Optional[Callable[[str, ActionResult], None]] = None,
    ):
        self.name = name
        self.actions: list[BaseAction] = []
        self.continue_on_error = continue_on_error
        self.on_action_complete = on_action_complete

    def add(self, action: BaseAction) -> "ActionChain":
        """添加 Action"""
        self.actions.append(action)
        return self

    def add_many(self, actions: list[BaseAction]) -> "ActionChain":
        """批量添加 Actions"""
        self.actions.extend(actions)
        return self

    async def execute(
        self,
        page: Any,
        context: Optional[dict] = None,
        parallel: bool = False,
        max_parallel: int = 5,
    ) -> ChainResult:
        """执行 Action 链"""
        context = context or {}
        result = ChainResult()

        logger.debug(f"Executing action chain '{self.name}' with {len(self.actions)} actions")

        if parallel:
            # 并行执行
            semaphore = asyncio.Semaphore(max_parallel)

            async def execute_with_semaphore(action: BaseAction) -> ActionResult:
                async with semaphore:
                    return await action.execute(page, context)

            action_results = await asyncio.gather(
                *[execute_with_semaphore(a) for a in self.actions],
                return_exceptions=True,
            )

            for ar in action_results:
                if isinstance(ar, Exception):
                    ar = ActionResult(status=ActionStatus.FAILED, error=str(ar))
                result.add(ar)
                self._notify_callback(action, ar)

        else:
            # 顺序执行
            for action in self.actions:
                action_result = await action.execute(page, context)
                result.add(action_result)

                self._notify_callback(action, action_result)

                if action_result.is_failed() and not self.continue_on_error:
                    logger.warning(f"Action chain stopped at {action.name}")
                    break

        logger.info(
            f"Action chain '{self.name}' complete: "
            f"{result.success}/{result.total} success ({result.success_rate:.1%})"
        )

        return result

    def _notify_callback(self, action: BaseAction, result: ActionResult) -> None:
        """通知回调"""
        if self.on_action_complete:
            try:
                self.on_action_complete(action.name, result)
            except Exception as e:
                logger.error(f"Callback error: {e}")

    def reset(self) -> None:
        """重置所有 Actions"""
        for action in self.actions:
            action.reset()

    def __len__(self) -> int:
        return len(self.actions)


class Workflow:
    """工作流 - 多个 Action 链的组合"""

    def __init__(self, name: str = "workflow"):
        self.name = name
        self.chains: list[ActionChain] = []
        self.shared_context: dict = {}

    def add_chain(self, chain: ActionChain) -> "Workflow":
        """添加 Action 链"""
        self.chains.append(chain)
        return self

    async def execute(
        self,
        page: Any,
        parallel_chains: bool = False,
    ) -> dict[str, ChainResult]:
        """执行工作流"""
        results = {}

        if parallel_chains:
            # 并行执行所有链
            tasks = [
                chain.execute(page, self.shared_context)
                for chain in self.chains
            ]
            chain_results = await asyncio.gather(*tasks)

            for chain, result in zip(self.chains, chain_results):
                results[chain.name] = result

        else:
            # 顺序执行所有链
            for chain in self.chains:
                result = await chain.execute(page, self.shared_context)
                results[chain.name] = result

                # 如果链失败且不继续，停止工作流
                if result.failed > 0 and not chain.continue_on_error:
                    break

        return results
