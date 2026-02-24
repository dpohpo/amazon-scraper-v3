"""
Amazon Scraper V3
商用级 Amazon 爬虫系统

A production-grade Amazon scraper with:
- Proxy pool management
- Browser factory with anti-detection
- Reusable Actions system
- Concurrent scheduler with batch queue
- Data extraction and storage
- Real-time monitoring dashboard
"""

__version__ = "3.0.0"
__author__ = "Alpha-Squad"

from config import Config, get_config

__all__ = [
    "__version__",
    "Config",
    "get_config",
]
