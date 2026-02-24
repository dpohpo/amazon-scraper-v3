"""
Proxy Models
代理数据模型
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ProxyProtocol(str, Enum):
    """代理协议类型"""
    HTTP = "http"
    HTTPS = "https"
    SOCKS5 = "socks5"


class ProxyStatus(str, Enum):
    """代理状态"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    FAILING = "failing"
    BANNED = "banned"


class ProxyInfo(BaseModel):
    """代理信息"""

    host: str
    port: int
    protocol: ProxyProtocol = ProxyProtocol.HTTP
    username: Optional[str] = None
    password: Optional[str] = None
    country: Optional[str] = None
    enabled: bool = True

    # 运行时状态
    status: ProxyStatus = ProxyStatus.INACTIVE
    last_check: Optional[datetime] = None
    last_success: Optional[datetime] = None
    failure_count: int = 0
    success_count: int = 0
    response_time_ms: Optional[float] = None

    # TOR 标识
    is_tor: bool = False

    @property
    def url(self) -> str:
        """获取代理 URL"""
        if self.username and self.password:
            return f"{self.protocol.value}://{self.username}:{self.password}@{self.host}:{self.port}"
        return f"{self.protocol.value}://{self.host}:{self.port}"

    @property
    def success_rate(self) -> float:
        """计算成功率"""
        total = self.success_count + self.failure_count
        if total == 0:
            return 0.0
        return self.success_count / total

    def mark_success(self, response_time_ms: float) -> None:
        """标记成功"""
        self.success_count += 1
        self.last_success = datetime.now()
        self.response_time_ms = response_time_ms
        self.failure_count = 0
        self.status = ProxyStatus.ACTIVE

    def mark_failure(self) -> None:
        """标记失败"""
        self.failure_count += 1
        if self.failure_count >= 3:
            self.status = ProxyStatus.FAILING

    def to_dict(self) -> dict:
        """转换为字典（隐藏密码）"""
        return {
            "host": self.host,
            "port": self.port,
            "protocol": self.protocol.value,
            "username": self.username,
            "password": "***" if self.password else None,
            "country": self.country,
            "enabled": self.enabled,
            "status": self.status.value,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "success_rate": self.success_rate,
            "response_time_ms": self.response_time_ms,
        }


@dataclass
class ProxyRequest:
    """代理请求"""

    url: str
    timeout: int = 10000
    method: str = "GET"
    headers: dict = field(default_factory=dict)


@dataclass
class ProxyResponse:
    """代理响应"""

    success: bool
    proxy: ProxyInfo
    response_time_ms: float
    error: Optional[str] = None
    status_code: Optional[int] = None
