"""
AI Extractor
使用 LLM 进行数据提取
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class LLMProvider(str, Enum):
    """LLM 提供商"""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    COHERE = "cohere"
    AZURE = "azure"


@dataclass
class ExtractionField:
    """提取字段定义"""
    name: str
    description: str
    type: str = "string"  # string, number, boolean, array, object
    required: bool = True
    examples: list[str] = field(default_factory=list)


@dataclass
class ExtractionSchema:
    """提取模式"""
    name: str
    description: str
    fields: list[ExtractionField]
    example: Optional[dict] = None

    def to_prompt(self) -> str:
        """转换为提示词格式"""
        lines = [
            f"# Extraction Schema: {self.name}",
            f"{self.description}\n",
            "Please extract the following fields from the provided content:",
        ]

        for f in self.fields:
            required = "required" if f.required else "optional"
            lines.append(f"- {f.name} ({f.type}, {required}): {f.description}")
            if f.examples:
                lines.append(f"  Examples: {', '.join(f.examples)}")

        if self.example:
            lines.append(f"\nExample output:\n{json.dumps(self.example, indent=2)}")

        return "\n".join(lines)

    def to_json_schema(self) -> dict:
        """转换为 JSON Schema"""
        properties = {}
        required_fields = []

        for f in self.fields:
            prop = {
                "type": f.type,
                "description": f.description,
            }
            if f.examples:
                prop["examples"] = f.examples
            properties[f.name] = prop

            if f.required:
                required_fields.append(f.name)

        return {
            "type": "object",
            "properties": properties,
            "required": required_fields,
        }


class AIExtractor:
    """AI 提取器"""

    def __init__(
        self,
        provider: LLMProvider = LLMProvider.ANTHROPIC,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.provider = provider
        self.api_key = api_key
        self.model = model

        # 默认模型
        if self.model is None:
            self.model = {
                LLMProvider.OPENAI: "gpt-4-turbo-preview",
                LLMProvider.ANTHROPIC: "claude-3-5-sonnet-20241022",
                LLMProvider.COHERE: "command-r-plus",
                LLMProvider.AZURE: "gpt-4",
            }.get(provider, "gpt-4")

        self._client = None

    def _get_client(self):
        """获取 LLM 客户端"""
        if self._client is not None:
            return self._client

        if self.provider == LLMProvider.OPENAI:
            try:
                import openai
                self._client = openai.AsyncOpenAI(api_key=self.api_key)
            except ImportError:
                raise ImportError("OpenAI not installed: pip install openai")

        elif self.provider == LLMProvider.ANTHROPIC:
            try:
                import anthropic
                self._client = anthropic.AsyncAnthropic(api_key=self.api_key)
            except ImportError:
                raise ImportError("Anthropic not installed: pip install anthropic")

        elif self.provider == LLMProvider.COHERE:
            try:
                import cohere
                self._client = cohere.AsyncClient(api_key=self.api_key)
            except ImportError:
                raise ImportError("Cohere not installed: pip install cohere")

        return self._client

    async def extract(
        self,
        content: str,
        schema: ExtractionSchema,
        instructions: Optional[str] = None,
    ) -> dict:
        """从内容中提取结构化数据"""
        client = self._get_client()

        # 构建提示词
        system_prompt = self._build_system_prompt(schema, instructions)
        user_prompt = self._build_user_prompt(content, schema)

        # 调用 LLM
        if self.provider == LLMProvider.OPENAI:
            return await self._extract_openai(client, system_prompt, user_prompt, schema)

        elif self.provider == LLMProvider.ANTHROPIC:
            return await self._extract_anthropic(client, system_prompt, user_prompt, schema)

        elif self.provider == LLMProvider.COHERE:
            return await self._extract_cohere(client, system_prompt, user_prompt, schema)

        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

    async def extract_batch(
        self,
        contents: list[str],
        schema: ExtractionSchema,
        instructions: Optional[str] = None,
        concurrent: int = 5,
    ) -> list[dict]:
        """批量提取"""
        import asyncio

        semaphore = asyncio.Semaphore(concurrent)

        async def extract_with_semaphore(content: str) -> dict:
            async with semaphore:
                return await self.extract(content, schema, instructions)

        tasks = [extract_with_semaphore(c) for c in contents]
        return await asyncio.gather(*tasks)

    def _build_system_prompt(
        self,
        schema: ExtractionSchema,
        instructions: Optional[str],
    ) -> str:
        """构建系统提示词"""
        base = (
            "You are a data extraction expert. "
            "Extract structured data from the provided content according to the schema. "
            "Return ONLY valid JSON, no additional text."
        )

        parts = [base]

        if instructions:
            parts.append(f"\nSpecial instructions:\n{instructions}")

        parts.append(f"\n{schema.to_prompt()}")

        return "\n".join(parts)

    def _build_user_prompt(self, content: str, schema: ExtractionSchema) -> str:
        """构建用户提示词"""
        # 限制内容长度
        max_length = 20000
        truncated = content[:max_length]
        if len(content) > max_length:
            truncated += "\n... (content truncated)"

        return f"Extract data from the following {schema.name}:\n\n{truncated}"

    async def _extract_openai(
        self,
        client,
        system_prompt: str,
        user_prompt: str,
        schema: ExtractionSchema,
    ) -> dict:
        """使用 OpenAI 提取"""
        response = await client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )

        content = response.choices[0].message.content
        return self._parse_and_validate(content, schema)

    async def _extract_anthropic(
        self,
        client,
        system_prompt: str,
        user_prompt: str,
        schema: ExtractionSchema,
    ) -> dict:
        """使用 Anthropic 提取"""
        response = await client.messages.create(
            model=self.model,
            max_tokens=4096,
            temperature=0,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_prompt},
            ],
        )

        content = response.content[0].text
        return self._parse_and_validate(content, schema)

    async def _extract_cohere(
        self,
        client,
        system_prompt: str,
        user_prompt: str,
        schema: ExtractionSchema,
    ) -> dict:
        """使用 Cohere 提取"""
        response = await client.chat(
            model=self.model,
            message=user_prompt,
            preamble=system_prompt,
            temperature=0,
        )

        content = response.text
        return self._parse_and_validate(content, schema)

    def _parse_and_validate(self, content: str, schema: ExtractionSchema) -> dict:
        """解析和验证输出"""
        try:
            # 尝试解析 JSON
            data = json.loads(content)

            # 基本验证
            for field in schema.fields:
                if field.required and field.name not in data:
                    # 设置默认值
                    if field.type == "string":
                        data[field.name] = ""
                    elif field.type == "number":
                        data[field.name] = 0
                    elif field.type == "boolean":
                        data[field.name] = False
                    elif field.type == "array":
                        data[field.name] = []
                    elif field.type == "object":
                        data[field.name] = {}

            return data

        except json.JSONDecodeError as e:
            # 尝试提取 JSON 代码块
            import re
            match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
            if match:
                return self._parse_and_validate(match.group(1), schema)

            raise ValueError(f"Failed to parse LLM output as JSON: {e}") from e


# 预定义的 Amazon 产品提取模式
AMAZON_PRODUCT_SCHEMA = ExtractionSchema(
    name="Amazon Product",
    description="Extract product information from Amazon product pages",
    fields=[
        ExtractionField(
            name="asin",
            description="Amazon Standard Identification Number (10-character alphanumeric)",
            type="string",
            examples=["B09XGFWK2Z", "B08ZHTG6KG"],
        ),
        ExtractionField(
            name="title",
            description="Product title/name",
            type="string",
        ),
        ExtractionField(
            name="price",
            description="Current product price",
            type="number",
            required=False,
        ),
        ExtractionField(
            name="currency",
            description="Price currency code",
            type="string",
            required=False,
            examples=["USD", "EUR", "GBP", "JPY"],
        ),
        ExtractionField(
            name="rating",
            description="Average customer rating (0-5)",
            type="number",
            required=False,
        ),
        ExtractionField(
            name="reviews_count",
            description="Number of customer reviews",
            type="number",
            required=False,
        ),
        ExtractionField(
            name="availability",
            description="Stock availability status",
            type="string",
            required=False,
            examples=["In Stock", "Out of Stock", "Available Soon"],
        ),
        ExtractionField(
            name="bullet_points",
            description="Product feature bullet points",
            type="array",
            required=False,
        ),
        ExtractionField(
            name="main_features",
            description="Key product features as key-value pairs",
            type="object",
            required=False,
        ),
    ],
    example={
        "asin": "B09XGFWK2Z",
        "title": "Example Product Name",
        "price": 29.99,
        "currency": "USD",
        "rating": 4.5,
        "reviews_count": 1234,
        "availability": "In Stock",
        "bullet_points": [
            "Feature 1",
            "Feature 2",
        ],
        "main_features": {
            "Brand": "Example Brand",
            "Color": "Black",
        },
    },
)
