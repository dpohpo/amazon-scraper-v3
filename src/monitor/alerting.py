"""
Alerting System
告警系统 - 基于规则的告警
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Optional

from loguru import logger

from .metrics import MetricsRegistry


class AlertSeverity(str, Enum):
    """告警严重程度"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class Alert:
    """告警"""
    id: str
    rule_name: str
    severity: AlertSeverity
    message: str
    triggered_at: datetime = field(default_factory=datetime.now)
    resolved: bool = False
    resolved_at: Optional[datetime] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "rule_name": self.rule_name,
            "severity": self.severity.value,
            "message": self.message,
            "triggered_at": self.triggered_at.isoformat(),
            "resolved": self.resolved,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "metadata": self.metadata,
        }


@dataclass
class AlertRule:
    """告警规则"""
    name: str
    condition: str  # 如 "error_rate > 0.5"
    severity: AlertSeverity
    message_template: str
    enabled: bool = True
    cooldown_seconds: int = 300  # 冷却时间
    evaluation_interval: int = 60  # 评估间隔（秒）

    # 运行时状态
    last_triggered: Optional[datetime] = None
    last_evaluation: Optional[datetime] = None

    def should_trigger(self, context: dict[str, Any]) -> bool:
        """评估是否应该触发"""
        if not self.enabled:
            return False

        # 检查冷却期
        if self.last_triggered:
            cooldown_until = self.last_triggered + timedelta(seconds=self.cooldown_seconds)
            if datetime.now() < cooldown_until:
                return False

        # 评估条件
        try:
            return self._evaluate_condition(context)
        except Exception as e:
            logger.error(f"Error evaluating rule {self.name}: {e}")
            return False

    def _evaluate_condition(self, context: dict[str, Any]) -> bool:
        """评估条件表达式"""
        # 简单的条件评估
        # 支持格式: "metric_name > value", "metric_name == value", etc.
        try:
            # 解析条件
            for op in [">=", "<=", "==", "!=", ">", "<"]:
                if op in self.condition:
                    parts = self.condition.split(op)
                    if len(parts) == 2:
                        metric_name = parts[0].strip()
                        threshold = float(parts[1].strip())

                        if metric_name in context:
                            value = float(context[metric_name])
                            if op == ">":
                                return value > threshold
                            elif op == ">=":
                                return value >= threshold
                            elif op == "<":
                                return value < threshold
                            elif op == "<=":
                                return value <= threshold
                            elif op == "==":
                                return value == threshold
                            elif op == "!=":
                                return value != threshold
        except (ValueError, IndexError):
            pass

        return False


class AlertChannel:
    """告警通道 - 发送告警通知"""

    async def send(self, alert: Alert) -> bool:
        """发送告警"""
        raise NotImplementedError


class LogAlertChannel(AlertChannel):
    """日志告警通道"""

    async def send(self, alert: Alert) -> bool:
        """记录告警到日志"""
        log_fn = {
            AlertSeverity.INFO: logger.info,
            AlertSeverity.WARNING: logger.warning,
            AlertSeverity.ERROR: logger.error,
            AlertSeverity.CRITICAL: logger.critical,
        }.get(alert.severity, logger.warning)

        log_fn(f"[ALERT] {alert.rule_name}: {alert.message}")
        return True


class WebhookAlertChannel(AlertChannel):
    """Webhook 告警通道"""

    def __init__(self, url: str):
        self.url = url

    async def send(self, alert: Alert) -> bool:
        """发送 Webhook"""
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.url,
                    json=alert.to_dict(),
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as response:
                    return response.status == 200
        except Exception as e:
            logger.error(f"Webhook error: {e}")
            return False


class AlertManager:
    """告警管理器"""

    def __init__(self, registry: Optional[MetricsRegistry] = None):
        self.registry = registry
        self.rules: list[AlertRule] = []
        self.channels: list[AlertChannel] = []
        self.alerts: list[Alert] = []
        self._running = False
        self._task: Optional[asyncio.Task] = None

    def add_rule(self, rule: AlertRule) -> None:
        """添加告警规则"""
        self.rules.append(rule)

    def add_channel(self, channel: AlertChannel) -> None:
        """添加告警通道"""
        self.channels.append(channel)

    def remove_rule(self, name: str) -> bool:
        """移除告警规则"""
        for i, rule in enumerate(self.rules):
            if rule.name == name:
                self.rules.pop(i)
                return True
        return False

    async def evaluate_rules(self, context: dict[str, Any]) -> list[Alert]:
        """评估所有规则"""
        triggered_alerts = []

        for rule in self.rules:
            rule.last_evaluation = datetime.now()

            if rule.should_trigger(context):
                alert = Alert(
                    id=f"{rule.name}-{datetime.now().timestamp()}",
                    rule_name=rule.name,
                    severity=rule.severity,
                    message=rule.message_template.format(**context),
                )

                self.alerts.append(alert)
                triggered_alerts.append(alert)
                rule.last_triggered = datetime.now()

                # 发送告警
                for channel in self.channels:
                    try:
                        await channel.send(alert)
                    except Exception as e:
                        logger.error(f"Error sending alert: {e}")

        return triggered_alerts

    async def start(self, context_getter: Callable[[], dict[str, Any]]) -> None:
        """启动告警管理器"""
        if self._running:
            return

        self._running = True
        self._task = asyncio.create_task(self._evaluation_loop(context_getter))
        logger.info("Alert manager started")

    async def stop(self) -> None:
        """停止告警管理器"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Alert manager stopped")

    async def _evaluation_loop(self, context_getter: Callable[[], dict[str, Any]]) -> None:
        """评估循环"""
        while self._running:
            try:
                context = context_getter()
                await self.evaluate_rules(context)

                # 根据最短的评估间隔等待
                interval = min((r.evaluation_interval for r in self.rules if r.enabled), default=60)
                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Alert evaluation error: {e}")
                await asyncio.sleep(60)

    def get_active_alerts(self) -> list[Alert]:
        """获取活跃告警（未解决的）"""
        return [a for a in self.alerts if not a.resolved]

    def get_recent_alerts(self, hours: int = 24) -> list[Alert]:
        """获取最近的告警"""
        cutoff = datetime.now() - timedelta(hours=hours)
        return [a for a in self.alerts if a.triggered_at >= cutoff]

    def resolve_alert(self, alert_id: str) -> bool:
        """解决告警"""
        for alert in self.alerts:
            if alert.id == alert_id:
                alert.resolved = True
                alert.resolved_at = datetime.now()
                return True
        return False
