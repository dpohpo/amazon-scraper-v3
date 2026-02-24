"""
Extraction Actions
数据提取 Actions
"""

import json
from typing import Any, Optional

from pydantic import BaseModel

from .base import ActionConfig, ActionResult, BaseAction


class ExtractTextAction(BaseAction):
    """提取元素文本"""

    def __init__(
        self,
        selector: str,
        attribute: Optional[str] = None,
        multiple: bool = False,
    ):
        super().__init__(ActionConfig(name="extract_text"))
        self.selector = selector
        self.attribute = attribute
        self.multiple = multiple

    async def _run(self, page: Any, context: dict) -> ActionResult:
        if self.multiple:
            elements = await page.query_selector_all(self.selector)
            if self.attribute:
                results = [await el.get_attribute(self.attribute) for el in elements]
            else:
                results = [await el.inner_text() for el in elements]
        else:
            element = await page.query_selector(self.selector)
            if element is None:
                results = None
            elif self.attribute:
                results = await element.get_attribute(self.attribute)
            else:
                results = await element.inner_text()

        return ActionResult(status="success", data=results)


class ExtractHTMLAction(BaseAction):
    """提取元素 HTML"""

    def __init__(
        self,
        selector: str,
        outer: bool = False,
    ):
        super().__init__(ActionConfig(name="extract_html"))
        self.selector = selector
        self.outer = outer

    async def _run(self, page: Any, context: dict) -> ActionResult:
        element = await page.query_selector(self.selector)
        if element is None:
            return ActionResult(status="failed", error="Element not found")

        if self.outer:
            html = await element.evaluate("el => el.outerHTML")
        else:
            html = await element.evaluate("el => el.innerHTML")

        return ActionResult(status="success", data=html)


class ExtractJSONAction(BaseAction):
    """从页面提取 JSON (LD+Data, window.__data 等)"""

    def __init__(self, source: str = "ld+json"):
        super().__init__(ActionConfig(name="extract_json"))
        self.source = source  # ld+json, window_data, custom

    async def _run(self, page: Any, context: dict) -> ActionResult:
        if self.source == "ld+json":
            # 提取 JSON-LD 结构化数据
            scripts = await page.query_selector_all('script[type="application/ld+json"]')
            results = []
            for script in scripts:
                text = await script.inner_text()
                try:
                    data = json.loads(text)
                    results.append(data)
                except json.JSONDecodeError:
                    pass
            return ActionResult(status="success", data=results)

        elif self.source == "window_data":
            # 提取 window.__data 等全局变量
            data = await page.evaluate("""
                () => {
                    const result = {};
                    for (const key of Object.keys(window)) {
                        if (key.startsWith('__')) {
                            try {
                                result[key] = JSON.parse(JSON.stringify(window[key]));
                            } catch (e) {
                                result[key] = '[circular or unclonable]';
                            }
                        }
                    }
                    return result;
                }
            """)
            return ActionResult(status="success", data=data)

        return ActionResult(status="failed", error=f"Unknown source: {self.source}")


class ExtractMultipleAction(BaseAction):
    """批量提取多个字段"""

    def __init__(self, fields: dict[str, str]):
        """
        Args:
            fields: {字段名: CSS选择器}
        """
        super().__init__(ActionConfig(name="extract_multiple"))
        self.fields = fields

    async def _run(self, page: Any, context: dict) -> ActionResult:
        results = {}

        for field_name, selector in self.fields.items():
            try:
                element = await page.query_selector(selector)
                if element:
                    text = await element.inner_text()
                    results[field_name] = text.strip()
                else:
                    results[field_name] = None
            except Exception as e:
                results[field_name] = f"Error: {e}"

        return ActionResult(status="success", data=results)


class EvaluateAction(BaseAction):
    """执行自定义 JavaScript"""

    def __init__(self, script: str, args: Optional[list] = None):
        super().__init__(ActionConfig(name="evaluate"))
        self.script = script
        self.args = args or []

    async def _run(self, page: Any, context: dict) -> ActionResult:
        result = await page.evaluate(self.script, *self.args)
        return ActionResult(status="success", data=result)


class GetAttributeAction(BaseAction):
    """获取元素属性"""

    def __init__(
        self,
        selector: str,
        attribute: str,
    ):
        super().__init__(ActionConfig(name="get_attribute"))
        self.selector = selector
        self.attribute = attribute

    async def _run(self, page: Any, context: dict) -> ActionResult:
        element = await page.query_selector(self.selector)
        if element is None:
            return ActionResult(status="failed", error="Element not found")

        value = await element.get_attribute(self.attribute)
        return ActionResult(status="success", data=value)
