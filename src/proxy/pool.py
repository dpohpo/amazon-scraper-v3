"""
Proxy Pool
代理池 - 管理和轮换代理
"""

import asyncio
import json
import random
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Optional

from loguru import logger

from .models import ProxyInfo, ProxyProtocol, ProxyStatus
from .validator import ProxyValidator


class RotationStrategy(str, Enum):
    """轮换策略"""
    ROUND_ROBIN = "round_robin"
    LEAST_USED = "least_used"
    RANDOM = "random"
    FASTEST = "fastest"


class ProxyPool:
    """代理池"""

    def __init__(
        self,
        validator: ProxyValidator,
        strategy: RotationStrategy = RotationStrategy.ROUND_ROBIN,
        max_failures: int = 3,
        cooldown_ms: int = 60000,
        cache_ttl_ms: int = 300000,
    ):
        self.validator = validator
        self.strategy = strategy
        self.max_failures = max_failures
        self.cooldown = timedelta(milliseconds=cooldown_ms)
        self.cache_ttl = timedelta(milliseconds=cache_ttl_ms)

        self._proxies: list[ProxyInfo] = []
        self._current_index = 0
        self._lock = asyncio.Lock()
        self._cooldown_until: dict[str, datetime] = {}

    @classmethod
    def from_config(cls, config: dict) -> "ProxyPool":
        """从配置创建代理池"""
        validator = ProxyValidator(
            check_url=config.get("validation", {}).get("check_url", "https://www.amazon.com"),
            timeout=config.get("validation", {}).get("timeout", 10000),
        )

        return cls(
            validator=validator,
            strategy=RotationStrategy(
                config.get("rotation", {}).get("strategy", "round_robin")
            ),
            max_failures=config.get("rotation", {}).get("max_failures", 3),
            cooldown_ms=config.get("rotation", {}).get("cooldown", 60000),
            cache_ttl_ms=config.get("validation", {}).get("cache_ttl", 300000),
        )

    async def load_from_file(self, path: str | Path) -> int:
        """从 JSON 文件加载代理"""
        path = Path(path)
        if not path.exists():
            logger.warning(f"Proxy file not found: {path}")
            return 0

        with open(path, "r") as f:
            data = json.load(f)

        count = 0
        for item in data.get("proxies", []):
            if not item.get("enabled", True):
                continue

            proxy = ProxyInfo(
                host=item["host"],
                port=item["port"],
                protocol=ProxyProtocol(item.get("protocol", "http")),
                username=item.get("username"),
                password=item.get("password"),
                country=item.get("country"),
                is_tor=item.get("type") == "tor",
            )
            self._proxies.append(proxy)
            count += 1

        logger.info(f"Loaded {count} proxies from {path}")
        return count

    def add_proxy(self, proxy: ProxyInfo) -> None:
        """添加代理"""
        self._proxies.append(proxy)

    def add_tor_proxies(self, ports: list[int]) -> int:
        """添加 TOR 代理"""
        count = 0
        for port in ports:
            proxy = ProxyInfo(
                host="127.0.0.1",
                port=port,
                protocol=ProxyProtocol.SOCKS5,
                is_tor=True,
            )
            self._proxies.append(proxy)
            count += 1

        if count > 0:
            logger.info(f"Added {count} TOR proxies")
        return count

    def remove_proxy(self, proxy: ProxyInfo) -> bool:
        """移除代理"""
        try:
            self._proxies.remove(proxy)
            return True
        except ValueError:
            return False

    def get_available_count(self) -> int:
        """获取可用代理数量"""
        return len([p for p in self._proxies if p.enabled and p.status == ProxyStatus.ACTIVE])

    def get_total_count(self) -> int:
        """获取总代理数量"""
        return len(self._proxies)

    async def acquire(self) -> Optional[ProxyInfo]:
        """获取一个可用代理"""
        async with self._lock:
            # 过滤可用代理
            available = [
                p
                for p in self._proxies
                if p.enabled
                and p.status == ProxyStatus.ACTIVE
                and self._is_not_in_cooldown(p)
            ]

            if not available:
                logger.warning("No available proxies")
                return None

            # 根据策略选择代理
            if self.strategy == RotationStrategy.ROUND_ROBIN:
                proxy = self._round_robin_select(available)
            elif self.strategy == RotationStrategy.LEAST_USED:
                proxy = min(available, key=lambda p: p.success_count)
            elif self.strategy == RotationStrategy.RANDOM:
                proxy = random.choice(available)
            elif self.strategy == RotationStrategy.FASTEST:
                proxy = min(
                    available,
                    key=lambda p: p.response_time_ms or float("inf"),
                )
            else:
                proxy = available[0]

            return proxy

    def _round_robin_select(self, available: list[ProxyInfo]) -> ProxyInfo:
        """Round-robin 选择"""
        if self._current_index >= len(available):
            self._current_index = 0
        proxy = available[self._current_index]
        self._current_index += 1
        return proxy

    def _is_not_in_cooldown(self, proxy: ProxyInfo) -> bool:
        """检查代理是否不在冷却期"""
        until = self._cooldown_until.get(f"{proxy.host}:{proxy.port}")
        if until is None:
            return True
        return datetime.now() > until

    async def release(self, proxy: ProxyInfo, success: bool) -> None:
        """释放代理（报告使用结果）"""
        if not success:
            proxy.mark_failure()

            # 进入冷却
            if proxy.failure_count >= self.max_failures:
                cooldown_key = f"{proxy.host}:{proxy.port}"
                self._cooldown_until[cooldown_key] = datetime.now() + self.cooldown
                logger.warning(
                    f"Proxy {proxy.host}:{proxy.port} entered cooldown "
                    f"(failures: {proxy.failure_count})"
                )

    async def validate_all(self, concurrent: int = 10) -> dict[str, int]:
        """验证所有代理"""
        logger.info(f"Validating {len(self._proxies)} proxies...")

        results = await self.validator.validate_batch(self._proxies, concurrent)

        stats = {
            "total": len(self._proxies),
            "active": 0,
            "failing": 0,
            "inactive": 0,
        }

        for r in results:
            if r.success:
                stats["active"] += 1
            else:
                stats["failing"] += 1

        logger.info(f"Validation complete: {stats}")
        return stats

    async def auto_refresh(self, interval_ms: int = 300000) -> None:
        """自动刷新代理状态"""
        while True:
            try:
                await self.validate_all()
                await asyncio.sleep(interval_ms / 1000)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Auto refresh error: {e}")
                await asyncio.sleep(60000)  # 出错后等待1分钟

    def get_stats(self) -> dict:
        """获取代理池统计"""
        active = [p for p in self._proxies if p.status == ProxyStatus.ACTIVE]
        failing = [p for p in self._proxies if p.status == ProxyStatus.FAILING]

        return {
            "total": len(self._proxies),
            "active": len(active),
            "failing": len(failing),
            "available": self.get_available_count(),
            "strategy": self.strategy.value,
        }

    def get_proxies_info(self) -> list[dict]:
        """获取所有代理信息"""
        return [p.to_dict() for p in self._proxies]
