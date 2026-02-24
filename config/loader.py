"""
Configuration Loader
配置加载器 - 支持 YAML 配置文件和环境变量覆盖
"""

import os
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, Field


class AmazonConfig(BaseModel):
    """Amazon 站点配置"""

    domains: dict[str, str] = Field(default_factory=lambda: {
        "us": "https://www.amazon.com",
        "cn": "https://www.amazon.cn",
        "jp": "https://www.amazon.co.jp",
        "uk": "https://www.amazon.co.uk",
        "de": "https://www.amazon.de",
    })
    default_domain: str = "us"

    class TimeoutConfig(BaseModel):
        page_load: int = 30000
        navigation: int = 15000
        element_wait: int = 5000

    class RetryConfig(BaseModel):
        max_attempts: int = 3
        backoff_base: int = 2
        initial_delay: int = 1000

    class AntiDetectionConfig(BaseModel):
        random_user_agent: bool = True
        random_screen_resolution: bool = True
        random_timezone: bool = True
        mouse_simulation: bool = True
        keyboard_simulation: bool = True

    timeout: TimeoutConfig = Field(default_factory=TimeoutConfig)
    retry: RetryConfig = Field(default_factory=RetryConfig)
    anti_detection: AntiDetectionConfig = Field(default_factory=AntiDetectionConfig)


class ProxyConfig(BaseModel):
    """代理配置"""

    class SourceConfig(BaseModel):
        type: str
        path: Optional[str] = None
        url: Optional[str] = None
        enabled: bool = True
        ports: Optional[list[int]] = None

    sources: list[SourceConfig] = Field(default_factory=list)

    class ValidationConfig(BaseModel):
        check_url: str = "https://www.amazon.com"
        timeout: int = 10000
        cache_ttl: int = 300000

    class RotationConfig(BaseModel):
        strategy: str = "round_robin"
        max_failures: int = 3
        cooldown: int = 60000

    validation: ValidationConfig = Field(default_factory=ValidationConfig)
    rotation: RotationConfig = Field(default_factory=RotationConfig)


class BrowserConfig(BaseModel):
    """浏览器配置"""

    type: str = "playwright"

    class LaunchConfig(BaseModel):
        headless: bool = True
        devtools: bool = False

    class ViewportConfig(BaseModel):
        random: bool = True
        presets: list[dict[str, int]] = Field(default_factory=lambda: [
            {"width": 1920, "height": 1080},
            {"width": 1366, "height": 768},
            {"width": 1440, "height": 900},
            {"width": 1536, "height": 864},
        ])

    class UserAgentConfig(BaseModel):
        random: bool = True
        pool: list[str] = Field(default_factory=lambda: [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Safari/605.1.15",
        ])

    class LocaleConfig(BaseModel):
        random: bool = False
        default: str = "en-US"
        pool: list[str] = Field(default_factory=lambda: ["en-US", "zh-CN", "ja-JP", "de-DE", "en-GB"])

    class TimezoneConfig(BaseModel):
        random: bool = False
        default: str = "America/New_York"
        pool: list[str] = Field(default_factory=lambda: [
            "America/New_York",
            "Asia/Shanghai",
            "Asia/Tokyo",
            "Europe/London",
            "Europe/Berlin",
        ])

    launch: LaunchConfig = Field(default_factory=LaunchConfig)
    viewport: ViewportConfig = Field(default_factory=ViewportConfig)
    user_agent: UserAgentConfig = Field(default_factory=UserAgentConfig)
    locale: LocaleConfig = Field(default_factory=LocaleConfig)
    timezone: TimezoneConfig = Field(default_factory=TimezoneConfig)


class SchedulerConfig(BaseModel):
    """调度器配置"""

    max_concurrent: int = 5

    class QueueConfig(BaseModel):
        type: str = "memory"
        max_size: int = 10000
        persistence: bool = True

    class PriorityConfig(BaseModel):
        levels: list[str] = Field(default_factory=lambda: ["low", "normal", "high", "urgent"])
        default: str = "normal"

    class BatchConfig(BaseModel):
        enabled: bool = True
        size: int = 10
        delay: int = 2000

    queue: QueueConfig = Field(default_factory=QueueConfig)
    priority: PriorityConfig = Field(default_factory=PriorityConfig)
    batch: BatchConfig = Field(default_factory=BatchConfig)


class ActionsConfig(BaseModel):
    """Actions 配置"""

    timeout: int = 60000

    class RetryConfig(BaseModel):
        max_attempts: int = 2
        on_failure: str = "continue"

    class ScreenshotConfig(BaseModel):
        on_error: bool = True
        on_success: bool = False
        format: str = "png"
        quality: int = 80

    class DumpConfig(BaseModel):
        on_error: bool = True
        format: str = "html"

    retry: RetryConfig = Field(default_factory=RetryConfig)
    screenshot: ScreenshotConfig = Field(default_factory=ScreenshotConfig)
    dump: DumpConfig = Field(default_factory=DumpConfig)


class ExtractorConfig(BaseModel):
    """数据提取配置"""

    engine: str = "dom"
    fields: list[str] = Field(default_factory=lambda: [
        "asin",
        "title",
        "price",
        "rating",
        "reviews_count",
        "availability",
        "bullet_points",
        "images",
        "description",
        "features",
        "reviews",
    ])

    class AIConfig(BaseModel):
        provider: str = ""
        model: str = ""
        max_tokens: int = 4000

    ai: AIConfig = Field(default_factory=AIConfig)


class StorageConfig(BaseModel):
    """存储配置"""

    type: str = "sqlite"

    class SQLiteConfig(BaseModel):
        path: str = "data/amazon_scraper.db"
        pool_size: int = 5

    class ExportConfig(BaseModel):
        formats: list[str] = Field(default_factory=lambda: ["json", "csv", "xlsx"])
        directory: str = "data/exports"

    class DeduplicationConfig(BaseModel):
        enabled: bool = True
        key: str = "asin"

    sqlite: SQLiteConfig = Field(default_factory=SQLiteConfig)
    export: ExportConfig = Field(default_factory=ExportConfig)
    deduplication: DeduplicationConfig = Field(default_factory=DeduplicationConfig)


class MonitorConfig(BaseModel):
    """监控配置"""

    class DashboardConfig(BaseModel):
        enabled: bool = True
        host: str = "127.0.0.1"
        port: int = 8080

    class MetricsConfig(BaseModel):
        enabled: bool = True
        retention_days: int = 30

    class AlertRule(BaseModel):
        condition: str
        severity: str

    class AlertsConfig(BaseModel):
        enabled: bool = True
        channels: list[str] = Field(default_factory=lambda: ["log"])
        rules: list[AlertRule] = Field(default_factory=lambda: [
            {"condition": "error_rate > 0.5", "severity": "warning"},
            {"condition": "proxy_failure_rate > 0.8", "severity": "critical"},
        ])

    dashboard: DashboardConfig = Field(default_factory=DashboardConfig)
    metrics: MetricsConfig = Field(default_factory=MetricsConfig)
    alerts: AlertsConfig = Field(default_factory=AlertsConfig)


class LoggingConfig(BaseModel):
    """日志配置"""

    level: str = "INFO"
    format: str = "json"

    class HandlerConfig(BaseModel):
        type: str
        path: Optional[str] = None
        max_size: Optional[int] = None
        backup_count: Optional[int] = None
        colored: Optional[bool] = None

    handlers: list[HandlerConfig] = Field(default_factory=lambda: [
        {"type": "file", "path": "logs/amazon-scraper.log", "max_size": 10485760, "backup_count": 5},
        {"type": "console", "colored": True},
    ])


class PerformanceConfig(BaseModel):
    """性能配置"""

    memory_limit_mb: int = 2048
    cpu_limit: int = 0
    min_disk_space_mb: int = 500
    gc_interval: int = 3600000


class AppConfig(BaseModel):
    """应用配置"""

    name: str = "amazon-scraper-v3"
    version: str = "3.0.0"
    environment: str = "production"
    debug: bool = False


class Config(BaseModel):
    """主配置类"""

    app: AppConfig = Field(default_factory=AppConfig)
    amazon: AmazonConfig = Field(default_factory=AmazonConfig)
    proxy: ProxyConfig = Field(default_factory=ProxyConfig)
    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    scheduler: SchedulerConfig = Field(default_factory=SchedulerConfig)
    actions: ActionsConfig = Field(default_factory=ActionsConfig)
    extractor: ExtractorConfig = Field(default_factory=ExtractorConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    monitor: MonitorConfig = Field(default_factory=MonitorConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    performance: PerformanceConfig = Field(default_factory=PerformanceConfig)

    _config_path: Optional[Path] = None

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Config":
        """从 YAML 文件加载配置"""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        config = cls(**data)
        config._config_path = path
        return config

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值，支持点号分隔的路径"""
        keys = key.split(".")
        value = self

        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            elif hasattr(value, k):
                value = getattr(value, k)
            elif hasattr(value, "model_dump"):
                value = value.model_dump().get(k)
            else:
                return default

            if value is None:
                return default

        return value

    def override_from_env(self) -> None:
        """从环境变量覆盖配置"""
        # Amazon domain
        if domain := os.getenv("AMAZON_DOMAIN"):
            self.amazon.default_domain = domain

        # Browser headless
        if headless := os.getenv("BROWSER_HEADLESS"):
            self.browser.launch.headless = headless.lower() == "true"

        # Scheduler max concurrent
        if concurrent := os.getenv("MAX_CONCURRENT"):
            self.scheduler.max_concurrent = int(concurrent)

        # Log level
        if log_level := os.getenv("LOG_LEVEL"):
            self.logging.level = log_level.upper()

        # Debug mode
        if debug := os.getenv("DEBUG"):
            self.app.debug = debug.lower() == "true"

    def get_amazon_url(self, domain: Optional[str] = None) -> str:
        """获取 Amazon 站点 URL"""
        domain = domain or self.amazon.default_domain
        return self.amazon.domains.get(domain, self.amazon.domains["us"])


# 全局配置实例
_config: Optional[Config] = None


def get_config(path: Optional[str | Path] = None) -> Config:
    """获取全局配置实例"""
    global _config

    if _config is None:
        if path is None:
            # 查找默认配置文件
            base_dir = Path(__file__).parent.parent
            default_paths = [
                base_dir / "config" / "default.yaml",
                base_dir / "config" / "config.yaml",
                Path.cwd() / "config" / "default.yaml",
            ]

            for p in default_paths:
                if p.exists():
                    path = p
                    break

        if path is None:
            _config = Config()
        else:
            _config = Config.from_yaml(path)

        # 应用环境变量覆盖
        _config.override_from_env()

    return _config


def reset_config() -> None:
    """重置全局配置（主要用于测试）"""
    global _config
    _config = None
