"""
Scheduler Models
调度器数据模型
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel


class TaskPriority(str, Enum):
    """任务优先级"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

    @classmethod
    def from_string(cls, value: str) -> "TaskPriority":
        try:
            return cls(value.lower())
        except ValueError:
            return cls.NORMAL

    def weight(self) -> int:
        """返回优先级权重（用于排序）"""
        return {
            TaskPriority.LOW: 0,
            TaskPriority.NORMAL: 1,
            TaskPriority.HIGH: 2,
            TaskPriority.URGENT: 3,
        }[self]


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


@dataclass
class Task:
    """任务"""
    id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    func: Optional[callable] = None
    args: tuple = field(default_factory=tuple)
    kwargs: dict = field(default_factory=dict)

    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING

    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    result: Any = None
    error: Optional[str] = None

    retry_count: int = 0
    max_retries: int = 0

    # 批处理相关
    batch_id: Optional[str] = None
    batch_index: int = 0

    # 元数据
    metadata: dict = field(default_factory=dict)

    @property
    def duration_ms(self) -> Optional[float]:
        """任务执行时长（毫秒）"""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds() * 1000
        return None

    @property
    def queued_duration_ms(self) -> Optional[float]:
        """排队时长（毫秒）"""
        if self.started_at:
            return (self.started_at - self.created_at).total_seconds() * 1000
        return None

    def mark_started(self) -> None:
        """标记任务开始"""
        self.status = TaskStatus.RUNNING
        self.started_at = datetime.now()

    def mark_completed(self, result: Any = None) -> None:
        """标记任务完成"""
        self.status = TaskStatus.COMPLETED
        self.completed_at = datetime.now()
        self.result = result

    def mark_failed(self, error: str) -> None:
        """标记任务失败"""
        self.status = TaskStatus.FAILED
        self.completed_at = datetime.now()
        self.error = error

    def can_retry(self) -> bool:
        """是否可以重试"""
        return self.retry_count < self.max_retries

    def increment_retry(self) -> None:
        """增加重试计数"""
        self.retry_count += 1
        self.status = TaskStatus.RETRYING

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "priority": self.priority.value,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_ms": self.duration_ms,
            "queued_duration_ms": self.queued_duration_ms,
            "result": str(self.result) if self.result is not None else None,
            "error": self.error,
            "retry_count": self.retry_count,
            "batch_id": self.batch_id,
        }


@dataclass
class Batch:
    """批次"""
    id: str = field(default_factory=lambda: str(uuid4()))
    tasks: list[Task] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)

    size: int = 10
    delay_ms: int = 2000

    @property
    def status(self) -> TaskStatus:
        """批次状态"""
        if not self.tasks:
            return TaskStatus.PENDING

        statuses = {t.status for t in self.tasks}

        if TaskStatus.RUNNING in statuses:
            return TaskStatus.RUNNING
        if TaskStatus.FAILED in statuses:
            return TaskStatus.FAILED
        if all(s == TaskStatus.COMPLETED for s in statuses):
            return TaskStatus.COMPLETED
        if TaskStatus.PENDING in statuses or TaskStatus.QUEUED in statuses:
            return TaskStatus.QUEUED

        return TaskStatus.PENDING

    @property
    def progress(self) -> float:
        """批次进度 (0-1)"""
        if not self.tasks:
            return 0.0
        completed = sum(1 for t in self.tasks if t.status == TaskStatus.COMPLETED)
        return completed / len(self.tasks)

    def add_task(self, task: Task) -> None:
        """添加任务到批次"""
        task.batch_id = self.id
        task.batch_index = len(self.tasks)
        self.tasks.append(task)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "task_count": len(self.tasks),
            "status": self.status.value,
            "progress": self.progress,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class WorkerStats:
    """Worker 统计"""
    id: str
    tasks_completed: int = 0
    tasks_failed: int = 0
    total_duration_ms: float = 0
    last_active: datetime = field(default_factory=datetime.now)

    @property
    def average_duration_ms(self) -> float:
        if self.tasks_completed == 0:
            return 0
        return self.total_duration_ms / self.tasks_completed

    def record_completion(self, duration_ms: float, success: bool) -> None:
        """记录任务完成"""
        self.last_active = datetime.now()
        self.total_duration_ms += duration_ms
        if success:
            self.tasks_completed += 1
        else:
            self.tasks_failed += 1
