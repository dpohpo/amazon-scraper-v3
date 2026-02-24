"""
Scheduler
并发调度器 - 管理多个 Worker 并发执行任务
"""

import asyncio
from datetime import datetime
from typing import Any, Callable, Optional

from loguru import logger

from .models import Batch, Task, TaskStatus, WorkerStats
from .queue import BatchQueue, TaskQueue


class Worker:
    """Worker - 执行任务的线程"""

    def __init__(
        self,
        worker_id: str,
        queue: TaskQueue,
        stats: WorkerStats,
    ):
        self.id = worker_id
        self.queue = queue
        self.stats = stats
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """启动 Worker"""
        self._running = True
        self._task = asyncio.create_task(self._worker_loop())
        logger.debug(f"Worker {self.id} started")

    async def stop(self) -> None:
        """停止 Worker"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.debug(f"Worker {self.id} stopped")

    async def _worker_loop(self) -> None:
        """Worker 主循环"""
        while self._running:
            try:
                # 从队列获取任务
                task = await asyncio.wait_for(self.queue.get(), timeout=1.0)

                if task is None:
                    continue

                # 执行任务
                await self._execute_task(task)

            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker {self.id} error: {e}")

    async def _execute_task(self, task: Task) -> None:
        """执行单个任务"""
        task.mark_started()
        logger.debug(f"Worker {self.id} executing task {task.id}")

        try:
            if task.func is None:
                raise ValueError("Task function is not set")

            # 执行任务函数
            if asyncio.iscoroutinefunction(task.func):
                result = await task.func(*task.args, **task.kwargs)
            else:
                result = task.func(*task.args, **task.kwargs)

            duration = task.duration_ms or 0
            self.stats.record_completion(duration, success=True)
            task.mark_completed(result)

            logger.debug(f"Task {task.id} completed in {duration:.0f}ms")

        except Exception as e:
            duration = task.duration_ms or 0
            self.stats.record_completion(duration, success=False)
            task.mark_failed(str(e))

            logger.error(f"Task {task.id} failed: {e}")

            # 重试逻辑
            if task.can_retry():
                task.increment_retry()
                await self.queue.put(task)
                logger.info(f"Task {task.id} queued for retry ({task.retry_count}/{task.max_retries})")


class Scheduler:
    """并发调度器"""

    def __init__(
        self,
        max_workers: int = 5,
        queue_size: int = 10000,
        batch_size: int = 10,
        batch_delay_ms: int = 2000,
    ):
        self.max_workers = max_workers
        self.queue = TaskQueue(max_size=queue_size)
        self.batch_queue = BatchQueue(batch_size, batch_delay_ms)

        self._workers: list[Worker] = []
        self._worker_stats: dict[str, WorkerStats] = {}
        self._running = False

        # 批处理任务
        self._batch_processor: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """启动调度器"""
        if self._running:
            return

        self._running = True

        # 创建并启动 Workers
        for i in range(self.max_workers):
            worker_id = f"worker-{i}"
            stats = WorkerStats(id=worker_id)
            self._worker_stats[worker_id] = stats

            worker = Worker(worker_id, self.queue, stats)
            self._workers.append(worker)
            await worker.start()

        # 启动批处理器
        self._batch_processor = asyncio.create_task(self._batch_loop())

        logger.info(f"Scheduler started with {self.max_workers} workers")

    async def stop(self) -> None:
        """停止调度器"""
        if not self._running:
            return

        self._running = False

        # 停止批处理器
        if self._batch_processor:
            self._batch_processor.cancel()
            try:
                await self._batch_processor
            except asyncio.CancelledError:
                pass

        # 停止所有 Workers
        for worker in self._workers:
            await worker.stop()

        self._workers.clear()
        logger.info("Scheduler stopped")

    async def submit(
        self,
        func: Callable,
        *args,
        name: str = "",
        priority: TaskPriority | str = TaskPriority.NORMAL,
        max_retries: int = 0,
        **kwargs,
    ) -> str:
        """提交任务"""
        if isinstance(priority, str):
            priority = TaskPriority.from_string(priority)

        task = Task(
            name=name or func.__name__,
            func=func,
            args=args,
            kwargs=kwargs,
            priority=priority,
            max_retries=max_retries,
        )

        await self.queue.put(task)
        return task.id

    async def submit_batch(
        self,
        func: Callable,
        items: list[Any],
        *args,
        name: str = "batch",
        priority: TaskPriority | str = TaskPriority.NORMAL,
        **kwargs,
    ) -> list[str]:
        """批量提交任务"""
        task_ids = []

        for item in items:
            task_id = await self.submit(
                func,
                item,
                *args,
                name=f"{name}-{item}",
                priority=priority,
                **kwargs,
            )
            task_ids.append(task_id)

        return task_ids

    async def wait_for_task(self, task_id: str, timeout_ms: Optional[int] = None) -> Optional[Task]:
        """等待任务完成"""
        start = datetime.now()

        while True:
            # 检查队列中的任务
            tasks = await self.queue.to_list()
            for task in tasks:
                if task.id == task_id:
                    if task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
                        return task

            # 检查超时
            if timeout_ms:
                elapsed = (datetime.now() - start).total_seconds() * 1000
                if elapsed >= timeout_ms:
                    return None

            await asyncio.sleep(0.1)

    async def _batch_loop(self) -> None:
        """批处理循环"""
        while self._running:
            try:
                # 等待批次就绪
                tasks = await self.batch_queue.wait_for_batch()

                if tasks:
                    # 将批次任务提交到主队列
                    for task in tasks:
                        await self.queue.put(task)

                    logger.debug(f"Batch of {len(tasks)} tasks submitted")

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Batch processor error: {e}")

    async def get_stats(self) -> dict:
        """获取调度器统计"""
        queue_stats = await self.queue.get_stats()

        worker_stats = []
        for stats in self._worker_stats.values():
            worker_stats.append({
                "id": stats.id,
                "tasks_completed": stats.tasks_completed,
                "tasks_failed": stats.tasks_failed,
                "average_duration_ms": stats.average_duration_ms,
                "last_active": stats.last_active.isoformat(),
            })

        return {
            "running": self._running,
            "max_workers": self.max_workers,
            "active_workers": len(self._workers),
            "queue": queue_stats,
            "workers": worker_stats,
        }

    async def get_queue_snapshot(self) -> list[dict]:
        """获取队列快照"""
        tasks = await self.queue.to_list()
        return [task.to_dict() for task in tasks]


# 全局调度器实例
_scheduler: Optional[Scheduler] = None


async def get_scheduler() -> Scheduler:
    """获取全局调度器"""
    global _scheduler
    if _scheduler is None:
        _scheduler = Scheduler()
        await _scheduler.start()
    return _scheduler


async def shutdown_scheduler() -> None:
    """关闭全局调度器"""
    global _scheduler
    if _scheduler:
        await _scheduler.stop()
        _scheduler = None
