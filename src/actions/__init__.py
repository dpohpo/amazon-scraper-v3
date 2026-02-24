"""
Actions Module
可复用 Actions 系统
"""

from .base import ActionConfig, ActionStatus, ActionResult, BaseAction
from .chain import ActionChain, ChainResult, Workflow
from .extraction import (
    EvaluateAction,
    ExtractHTMLAction,
    ExtractJSONAction,
    ExtractMultipleAction,
    ExtractTextAction,
    GetAttributeAction,
)
from .interaction import (
    ClickAction,
    FillAction,
    HoverAction,
    PressKeyAction,
    ScreenshotAction,
    SelectAction,
    TypeAction,
)
from .navigation import (
    NavigateAction,
    ScrollAction,
    WaitForLoadAction,
    WaitForSelectorAction,
    WaitForTextAction,
)

__all__ = [
    # Base
    "ActionConfig",
    "ActionStatus",
    "ActionResult",
    "BaseAction",
    # Chain
    "ActionChain",
    "ChainResult",
    "Workflow",
    # Navigation
    "NavigateAction",
    "WaitForSelectorAction",
    "WaitForTextAction",
    "ScrollAction",
    "WaitForLoadAction",
    # Interaction
    "ClickAction",
    "FillAction",
    "TypeAction",
    "SelectAction",
    "HoverAction",
    "PressKeyAction",
    "ScreenshotAction",
    # Extraction
    "ExtractTextAction",
    "ExtractHTMLAction",
    "ExtractJSONAction",
    "ExtractMultipleAction",
    "EvaluateAction",
    "GetAttributeAction",
]
