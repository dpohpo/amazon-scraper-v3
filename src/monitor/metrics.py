"""
Metrics Collection
指标收集模块
"""

import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Optional

from pydantic import BaseModel


class MetricType(str, Enum):
    """指标类型"""
    COUNTER = "counter"      # 计数器 (只增不减)
    GAUGE = "gauge"          # 仪表盘 (可增可减)
    HISTOGRAM = "histogram"  # 直方图 (分布统计)
    SUMMARY = "summary"      # 摘要 (统计信息)


@dataclass
class MetricValue:
    """指标值"""
    timestamp: datetime
    value: float
    labels: dict[str, str] = field(default_factory=dict)


class Metric:
    """基础指标"""

    def __init__(
        self,
        name: str,
        description: str,
        type: MetricType,
        labels: Optional[dict[str, str]] = None,
    ):
        self.name = name
        self.description = description
        self.type = type
        self.labels = labels or {}
        self.created_at = datetime.now()

    def get_value(self) -> float:
        """获取当前值"""
        raise NotImplementedError

    def reset(self) -> None:
        """重置指标"""
        raise NotImplementedError


class Counter(Metric):
    """计数器"""

    def __init__(
        self,
        name: str,
        description: str = "",
        labels: Optional[dict[str, str]] = None,
    ):
        super().__init__(name, description, MetricType.COUNTER, labels)
        self._value = 0.0

    def inc(self, delta: float = 1.0) -> None:
        """增加计数"""
        if delta < 0:
            raise ValueError("Counter can only increment")
        self._value += delta

    def get_value(self) -> float:
        return self._value

    def reset(self) -> None:
        self._value = 0.0


class Gauge(Metric):
    """仪表盘"""

    def __init__(
        self,
        name: str,
        description: str = "",
        labels: Optional[dict[str, str]] = None,
    ):
        super().__init__(name, description, MetricType.GAUGE, labels)
        self._value = 0.0

    def set(self, value: float) -> None:
        """设置值"""
        self._value = value

    def inc(self, delta: float = 1.0) -> None:
        """增加"""
        self._value += delta

    def dec(self, delta: float = 1.0) -> None:
        """减少"""
        self._value -= delta

    def get_value(self) -> float:
        return self._value

    def reset(self) -> None:
        self._value = 0.0


class Histogram(Metric):
    """直方图"""

    def __init__(
        self,
        name: str,
        description: str = "",
        buckets: Optional[list[float]] = None,
        labels: Optional[dict[str, str]] = None,
    ):
        super().__init__(name, description, MetricType.HISTOGRAM, labels)
        # 默认 Prometheus 风格桶
        self.buckets = buckets or [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10]
        self._counts = [0.0] * (len(self.buckets) + 1)  # +inf 桶
        self._sum = 0.0
        self._count = 0

    def observe(self, value: float) -> None:
        """观察一个值"""
        self._count += 1
        self._sum += value

        # 找到合适的桶
        for i, bucket in enumerate(self.buckets):
            if value <= bucket:
                self._counts[i] += 1
                return
        # +inf 桶
        self._counts[-1] += 1

    def get_value(self) -> float:
        return self._count

    def get_buckets(self) -> dict[str, float]:
        """获取桶计数"""
        result = {}
        cumulative = 0.0
        for i, bucket in enumerate(self.buckets):
            cumulative += self._counts[i]
            result[f"le_{bucket}"] = cumulative
        result[f"le_+Inf"] = cumulative + self._counts[-1]
        return result

    def reset(self) -> None:
        self._counts = [0.0] * len(self._counts)
        self._sum = 0.0
        self._count = 0


class Summary(Metric):
    """摘要 - 存储样本值计算分位数"""

    def __init__(
        self,
        name: str,
        description: str = "",
        quantiles: Optional[list[float]] = None,
        max_age_seconds: int = 600,
        max_samples: int = 1000,
        labels: Optional[dict[str, str]] = None,
    ):
        super().__init__(name, description, MetricType.SUMMARY, labels)
        self.quantiles = quantiles or [0.5, 0.9, 0.95, 0.99]
        self.max_age = timedelta(seconds=max_age_seconds)
        self.max_samples = max_samples

        self._samples: deque[tuple[datetime, float]] = deque()
        self._count = 0
        self._sum = 0.0

    def observe(self, value: float) -> None:
        """观察一个值"""
        now = datetime.now()
        self._samples.append((now, value))
        self._count += 1
        self._sum += value

        # 清理过期样本
        cutoff = now - self.max_age
        while self._samples and self._samples[0][0] < cutoff:
            _, old_value = self._samples.popleft()
            self._count -= 1
            self._sum -= old_value

        # 限制样本数
        while len(self._samples) > self.max_samples:
            _, old_value = self._samples.popleft()
            self._count -= 1
            self._sum -= old_value

    def get_value(self) -> float:
        return self._count

    def get_quantiles(self) -> dict[str, float]:
        """计算分位数"""
        if not self._samples:
            return {f"p{int(q*100)}": 0.0 for q in self.quantiles}

        values = sorted([v for _, v in self._samples])
        n = len(values)

        result = {}
        for q in self.quantiles:
            idx = int(q * (n - 1))
            result[f"p{int(q*100)}"] = values[idx]

        return result

    def reset(self) -> None:
        self._samples.clear()
        self._count = 0
        self._sum = 0.0


class MetricsRegistry:
    """指标注册表"""

    def __init__(self):
        self._metrics: dict[str, Metric] = {}

    def register(self, metric: Metric) -> Metric:
        """注册指标"""
        if metric.name in self._metrics:
            raise ValueError(f"Metric {metric.name} already registered")
        self._metrics[metric.name] = metric
        return metric

    def get(self, name: str) -> Optional[Metric]:
        """获取指标"""
        return self._metrics.get(name)

    def unregister(self, name: str) -> bool:
        """注销指标"""
        if name in self._metrics:
            del self._metrics[name]
            return True
        return False

    def get_all(self) -> dict[str, Metric]:
        """获取所有指标"""
        return self._metrics.copy()

    def reset_all(self) -> None:
        """重置所有指标"""
        for metric in self._metrics.values():
            metric.reset()

    def to_dict(self) -> dict:
        """导出为字典"""
        result = {}
        for name, metric in self._metrics.items():
            result[name] = {
                "type": metric.type.value,
                "description": metric.description,
                "value": metric.get_value(),
                "labels": metric.labels,
            }
            if isinstance(metric, Histogram):
                result[name]["buckets"] = metric.get_buckets()
            elif isinstance(metric, Summary):
                result[name]["quantiles"] = metric.get_quantiles()
        return result

    def to_prometheus(self) -> str:
        """导出为 Prometheus 格式"""
        lines = []

        for name, metric in self._metrics.items():
            # HELP 和 TYPE
            lines.append(f"# HELP {name} {metric.description}")
            lines.append(f"# TYPE {name} {metric.type.value}")

            # 值
            if isinstance(metric, (Counter, Gauge)):
                labels_str = self._format_labels(metric.labels)
                lines.append(f"{name}{labels_str} {metric.get_value()}")

            elif isinstance(metric, Histogram):
                for bucket, count in metric.get_buckets().items():
                    labels = {**metric.labels, "le": bucket.replace("le_", "")}
                    labels_str = self._format_labels(labels)
                    lines.append(f"{name}_bucket{labels_str} {count}")
                labels_str = self._format_labels(metric.labels)
                lines.append(f"{name}_sum{labels_str} {metric._sum}")
                lines.append(f"{name}_count{labels_str} {metric._count}")

            elif isinstance(metric, Summary):
                for quantile, value in metric.get_quantiles().items():
                    labels = {**metric.labels, "quantile": quantile.replace("p", "")}
                    labels_str = self._format_labels(labels)
                    lines.append(f"{name}{labels_str} {value}")
                labels_str = self._format_labels(metric.labels)
                lines.append(f"{name}_sum{labels_str} {metric._sum}")
                lines.append(f"{name}_count{labels_str} {metric._count}")

            lines.append("")  # 空行分隔

        return "\n".join(lines)

    def _format_labels(self, labels: dict[str, str]) -> str:
        """格式化标签"""
        if not labels:
            return ""
        pairs = [f'{k}="{v}"' for k, v in labels.items()]
        return "{" + ",".join(pairs) + "}"


# 全局注册表
_registry = MetricsRegistry()


def get_registry() -> MetricsRegistry:
    """获取全局注册表"""
    return _registry


def counter(name: str, description: str = "", labels: Optional[dict[str, str]] = None) -> Counter:
    """创建或获取计数器"""
    metric = _registry.get(name)
    if metric is None:
        metric = Counter(name, description, labels)
        _registry.register(metric)
    elif not isinstance(metric, Counter):
        raise ValueError(f"Metric {name} is not a Counter")
    return metric


def gauge(name: str, description: str = "", labels: Optional[dict[str, str]] = None) -> Gauge:
    """创建或获取仪表盘"""
    metric = _registry.get(name)
    if metric is None:
        metric = Gauge(name, description, labels)
        _registry.register(metric)
    elif not isinstance(metric, Gauge):
        raise ValueError(f"Metric {name} is not a Gauge")
    return metric


def histogram(
    name: str,
    description: str = "",
    buckets: Optional[list[float]] = None,
    labels: Optional[dict[str, str]] = None,
) -> Histogram:
    """创建或获取直方图"""
    metric = _registry.get(name)
    if metric is None:
        metric = Histogram(name, description, buckets, labels)
        _registry.register(metric)
    elif not isinstance(metric, Histogram):
        raise ValueError(f"Metric {name} is not a Histogram")
    return metric


def summary(
    name: str,
    description: str = "",
    quantiles: Optional[list[float]] = None,
    labels: Optional[dict[str, str]] = None,
) -> Summary:
    """创建或获取摘要"""
    metric = _registry.get(name)
    if metric is None:
        metric = Summary(name, description, quantiles, labels=labels)
        _registry.register(metric)
    elif not isinstance(metric, Summary):
        raise ValueError(f"Metric {name} is not a Summary")
    return metric
