"""
Task Queue
任务队列 - 支持优先级的线程安全队列
"""

import asyncio
import heapq
from collections import deque
from datetime import datetime
from typing import Optional

from loguru import logger

from .models import Task, TaskPriority, TaskStatus


class TaskQueue:
    """任务队列（支持优先级）"""

    def __init__(self, max_size: int = 10000):
        self._max_size = max_size
        self._queue: list[tuple[int, float, Task]] = []  # (优先级负数, 时间戳, 任务)
        self._pending: deque[Task] = deque()
        self._lock = asyncio.Lock()
        self._not_empty = asyncio.Condition(self._lock)
        self._counter = 0

        # 统计
        self._total_enqueued = 0
        self._total_dequeued = 0

    async def put(self, task: Task) -> bool:
        """添加任务到队列"""
        async with self._lock:
            if len(self._queue) >= self._max_size:
                logger.warning(f"Queue is full ({self._max_size}), rejecting task {task.id}")
                return False

            # 使用负优先级，因为 heapq 是最小堆
            priority_weight = -task.priority.weight()
            timestamp = datetime.now().timestamp()

            heapq.heappush(self._queue, (priority_weight, self._counter, task))
            self._counter += 1
            self._total_enqueued += 1

            task.status = TaskStatus.QUEUED

            self._not_empty.notify()
            logger.debug(f"Task {task.id} queued (priority: {task.priority.value})")

            return True

    async def get(self) -> Optional[Task]:
        """从队列获取任务（阻塞）"""
        async with self._lock:
            while len(self._queue) == 0:
                await self._not_empty.wait()

            if not self._queue:
                return None

            _, _, task = heapq.heappop(self._queue)
            self._total_dequeued += 1

            logger.debug(f"Task {task.id} dequeued")
            return task

    async def get_nowait(self) -> Optional[Task]:
        """从队列获取任务（非阻塞）"""
        async with self._lock:
            if not self._queue:
                return None

            _, _, task = heapq.heappop(self._queue)
            self._total_dequeued += 1

            return task

    async def peek(self) -> Optional[Task]:
        """查看下一个任务（不移除）"""
        async with self._lock:
            if not self._queue:
                return None
            return self._queue[0][2]

    def size(self) -> int:
        """获取队列大小"""
        return len(self._queue)

    async def clear(self) -> int:
        """清空队列"""
        async with self._lock:
            count = len(self._queue)
            self._queue.clear()
            self._counter = 0
            return count

    def is_empty(self) -> bool:
        """队列是否为空"""
        return len(self._queue) == 0

    def is_full(self) -> bool:
        """队列是否已满"""
        return len(self._queue) >= self._max_size

    async def remove(self, task_id: str) -> bool:
        """移除特定任务"""
        async with self._lock:
            for i, (_, _, task) in enumerate(self._queue):
                if task.id == task_id:
                    del self._queue[i]
                    heapq.heapify(self._queue)
                    task.status = TaskStatus.CANCELLED
                    logger.debug(f"Task {task_id} removed from queue")
                    return True
            return False

    async def get_by_status(self, status: TaskStatus) -> list[Task]:
        """按状态获取任务"""
        async with self._lock:
            return [
                task for _, _, task in self._queue
                if task.status == status
            ]

    async def get_stats(self) -> dict:
        """获取队列统计"""
        async with self._lock:
            # 统计各优先级任务数
            priority_counts = {p.value: 0 for p in TaskPriority}
            for _, _, task in self._queue:
                priority_counts[task.priority.value] += 1

            return {
                "size": len(self._queue),
                "max_size": self._max_size,
                "total_enqueued": self._total_enqueued,
                "total_dequeued": self._total_dequeued,
                "priority_distribution": priority_counts,
            }

    async def to_list(self) -> list[Task]:
        """转换为列表（按优先级排序）"""
        async with self._lock:
            return [task for _, _, task in sorted(self._queue)]


class BatchQueue:
    """批处理队列"""

    def __init__(
        self,
        batch_size: int = 10,
        batch_delay_ms: int = 2000,
    ):
        self.batch_size = batch_size
        self.batch_delay_ms = batch_delay_ms

        self._tasks: list[Task] = []
        self._lock = asyncio.Lock()
        self._ready_event = asyncio.Event()

    async def add(self, task: Task) -> bool:
        """添加任务"""
        async with self._lock:
            self._tasks.append(task)
            task.status = TaskStatus.QUEUED

            # 如果达到批次大小，触发就绪事件
            if len(self._tasks) >= self.batch_size:
                self._ready_event.set()

            return True

    async def flush(self) -> list[Task]:
        """刷新并获取所有待处理任务"""
        async with self._lock:
            tasks = self._tasks.copy()
            self._tasks.clear()
            self._ready_event.clear()
            return tasks

    async def wait_for_batch(self, timeout_ms: Optional[int] = None) -> list[Task]:
        """等待批次就绪"""
        try:
            # 等待达到批次大小或超时
            await asyncio.wait_for(
                self._ready_event.wait(),
                timeout=timeout_ms / 1000 if timeout_ms else self.batch_delay_ms / 1000,
            )
        except asyncio.TimeoutError:
            pass  # 超时后返回当前积累的任务

        return await self.flush()

    async def peek_size(self) -> int:
        """查看当前积累的任务数"""
        async with self._lock:
            return len(self._tasks)

    async def clear(self) -> int:
        """清空队列"""
        async with self._lock:
            count = len(self._tasks)
            self._tasks.clear()
            self._ready_event.clear()
            return count
