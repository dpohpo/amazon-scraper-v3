"""
Browser Factory Module
浏览器工厂模块
"""

from .factory import BrowserFactory, get_factory, shutdown_factory
from .models import BrowserInstance, BrowserOptions, BrowserType, Viewport
from .profiles import ProfileGenerator, default_generator, for_domain

__all__ = [
    "BrowserFactory",
    "BrowserInstance",
    "BrowserOptions",
    "BrowserType",
    "Viewport",
    "ProfileGenerator",
    "default_generator",
    "for_domain",
    "get_factory",
    "shutdown_factory",
]
