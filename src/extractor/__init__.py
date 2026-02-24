"""
Extractor Module
数据提取模块 - DOM 解析和 AI 提取
"""

from .ai_extractor import (
    AIExtractor,
    AMAZON_PRODUCT_SCHEMA,
    ExtractionField,
    ExtractionSchema,
    LLMProvider,
)
from .amazon_parser import (
    AmazonProduct,
    AmazonProductParser,
    Availability,
    build_amazon_url,
    extract_asin,
)

__all__ = [
    # Amazon Parser
    "AmazonProduct",
    "AmazonProductParser",
    "Availability",
    "build_amazon_url",
    "extract_asin",
    # AI Extractor
    "AIExtractor",
    "ExtractionSchema",
    "ExtractionField",
    "LLMProvider",
    "AMAZON_PRODUCT_SCHEMA",
]
