"""
Amazon Product Parser
Amazon 产品解析器 - 从 DOM 中提取产品信息
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class Availability(str, Enum):
    """库存状态"""
    IN_STOCK = "in_stock"
    OUT_OF_STOCK = "out_of_stock"
    AVAILABLE_SOON = "available_soon"
    UNKNOWN = "unknown"


@dataclass
class AmazonProduct:
    """Amazon 产品数据"""
    asin: str
    title: str = ""
    price: Optional[float] = None
    currency: str = "USD"

    # 评分和评论
    rating: Optional[float] = None
    reviews_count: int = 0

    # 库存
    availability: Availability = Availability.UNKNOWN
    stock_message: str = ""

    # 产品详情
    bullet_points: list[str] = field(default_factory=list)
    description: str = ""
    features: dict[str, str] = field(default_factory=dict)

    # 图片
    images: list[str] = field(default_factory=list)
    main_image: str = ""

    # 变体
    variations: dict[str, list[str]] = field(default_factory=dict)

    # BSR (Best Seller Rank)
    bsr: Optional[int] = None
    bsr_category: str = ""

    # 元数据
    url: str = ""
    domain: str = "amazon.com"
    scraped_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "asin": self.asin,
            "title": self.title,
            "price": self.price,
            "currency": self.currency,
            "rating": self.rating,
            "reviews_count": self.reviews_count,
            "availability": self.availability.value,
            "stock_message": self.stock_message,
            "bullet_points": self.bullet_points,
            "description": self.description,
            "features": self.features,
            "images": self.images,
            "main_image": self.main_image,
            "variations": self.variations,
            "bsr": self.bsr,
            "bsr_category": self.bsr_category,
            "url": self.url,
            "domain": self.domain,
            "scraped_at": self.scraped_at.isoformat(),
        }


class AmazonProductParser:
    """Amazon 产品解析器"""

    # Amazon 选择器 (支持多语言)
    SELECTORS = {
        "title": [
            "#productTitle",
            "#title h1",
            ".product-title",
            "[data-product-title]",
        ],
        "price": [
            "#priceblock_ourprice",
            "#priceblock_dealprice",
            ".a-price .a-offscreen",
            "#price_inside_buybox",
            ".a-price-whole",
        ],
        "rating": [
            "[data-hook='average-star-rating'] span",
            ".a-icon-alt",
            "[data-hook='review-stars-linked'] span",
            "#acrPopover .a-icon-alt",
        ],
        "reviews_count": [
            "[data-hook='total-review-count']",
            "#acrCustomerReviewText",
            "[data-hook='rating-count'] span",
        ],
        "availability": [
            "#availability",
            "#availability span",
            "#deliverToLabel",
            "[data-hook='availability']",
            "#outOfStock",
        ],
        "bullet_points": [
            "#feature-bullets ul li",
            "#feature-bullets span[data-hook='feature-bullet-list-item']",
            ".a-unordered-list.a-vertical.a-spacing-mini li",
        ],
        "description": [
            "#productDescription",
            "#bookDescription_feature_div",
            "[data-hook='product-description']",
        ],
        "images": [
            "#altImages img",
            ".a-spacing-small img[alt]",
            "#landingImage",
        ],
        "bsr": [
            "#productDetails_detailBullets_sections1 tr",
            "#SalesRank",
            "[data-hook='see-all-reviews-link']",
        ],
    }

    # 价格正则
    PRICE_PATTERNS = [
        r"[\$€£¥]?\s*([\d,]+\.?\d*)",  # $123.45, €123,45
        r"([\d,]+\.?\d*)\s*(?:USD|EUR|GBP|JPY|CNY)",
    ]

    # 评分正则
    RATING_PATTERN = r"([\d\.]+)\s*out\s*of\s*5"

    def __init__(self):
        self.selectors = self.SELECTORS.copy()

    async def parse(self, page: Any, asin: str, url: str = "") -> AmazonProduct:
        """解析产品页面"""
        product = AmazonProduct(asin=asin, url=url)

        # 提取域名
        if url:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            product.domain = parsed.netloc.replace("www.", "")

        # 提取各个字段
        product.title = await self._extract_title(page)
        product.price, product.currency = await self._extract_price(page)
        product.rating = await self._extract_rating(page)
        product.reviews_count = await self._extract_reviews_count(page)
        product.availability, product.stock_message = await self._extract_availability(page)
        product.bullet_points = await self._extract_bullet_points(page)
        product.description = await self._extract_description(page)
        product.images = await self._extract_images(page)
        product.bsr, product.bsr_category = await self._extract_bsr(page)

        # 设置主图
        if product.images:
            product.main_image = product.images[0]

        return product

    async def _extract_title(self, page: Any) -> str:
        """提取标题"""
        for selector in self.selectors["title"]:
            try:
                el = await page.query_selector(selector)
                if el:
                    text = await el.inner_text()
                    return text.strip()
            except Exception:
                continue
        return ""

    async def _extract_price(self, page: Any) -> tuple[Optional[float], str]:
        """提取价格"""
        for selector in self.selectors["price"]:
            try:
                el = await page.query_selector(selector)
                if el:
                    text = await el.inner_text()
                    # 使用正则提取价格
                    for pattern in self.PRICE_PATTERNS:
                        match = re.search(pattern, text)
                        if match:
                            price_str = match.group(1).replace(",", "")
                            try:
                                price = float(price_str)
                                # 确定货币
                                currency = "USD"
                                if "$" in text or "USD" in text:
                                    currency = "USD"
                                elif "€" in text or "EUR" in text:
                                    currency = "EUR"
                                elif "£" in text or "GBP" in text:
                                    currency = "GBP"
                                elif "¥" in text or "JPY" in text or "CNY" in text:
                                    currency = text.count("JPY") > 0 and "JPY" or "CNY"
                                return price, currency
                            except ValueError:
                                pass
            except Exception:
                continue
        return None, "USD"

    async def _extract_rating(self, page: Any) -> Optional[float]:
        """提取评分"""
        for selector in self.selectors["rating"]:
            try:
                el = await page.query_selector(selector)
                if el:
                    text = await el.get_attribute("alt") or await el.inner_text()
                    match = re.search(self.RATING_PATTERN, text)
                    if match:
                        return float(match.group(1))
            except Exception:
                continue
        return None

    async def _extract_reviews_count(self, page: Any) -> int:
        """提取评论数"""
        for selector in self.selectors["reviews_count"]:
            try:
                el = await page.query_selector(selector)
                if el:
                    text = await el.inner_text()
                    # 提取数字
                    match = re.search(r"([\d,]+)", text.replace(",", ""))
                    if match:
                        return int(match.group(1))
            except Exception:
                continue
        return 0

    async def _extract_availability(self, page: Any) -> tuple[Availability, str]:
        """提取库存状态"""
        for selector in self.selectors["availability"]:
            try:
                el = await page.query_selector(selector)
                if el:
                    text = await el.inner_text().lower().strip()

                    if "in stock" in text or "有货" in text or "通常" in text:
                        return Availability.IN_STOCK, text
                    elif "out of stock" in text or "无货" in text or "目前" in text:
                        return Availability.OUT_OF_STOCK, text
                    elif "available" in text or "即将" in text:
                        return Availability.AVAILABLE_SOON, text
            except Exception:
                continue
        return Availability.UNKNOWN, ""

    async def _extract_bullet_points(self, page: Any) -> list[str]:
        """提取要点列表"""
        for selector in self.selectors["bullet_points"]:
            try:
                elements = await page.query_selector_all(selector)
                if elements:
                    points = []
                    for el in elements:
                        text = await el.inner_text()
                        if text and len(text.strip()) > 3:
                            points.append(text.strip())
                    if points:
                        return points
            except Exception:
                continue
        return []

    async def _extract_description(self, page: Any) -> str:
        """提取描述"""
        for selector in self.selectors["description"]:
            try:
                el = await page.query_selector(selector)
                if el:
                    text = await el.inner_text()
                    return text.strip()
            except Exception:
                continue
        return ""

    async def _extract_images(self, page: Any) -> list[str]:
        """提取图片 URL"""
        images = set()
        for selector in self.selectors["images"]:
            try:
                elements = await page.query_selector_all(selector)
                for el in elements:
                    src = await el.get_attribute("src") or await el.get_attribute("data-src")
                    if src and ("images-amazon" in src or "media-amazon" in src):
                        # 获取高清版本
                        high_res = src.replace("._AC_SX300_.jpg", "").replace("._SX300_.jpg", "")
                        images.add(high_res)
            except Exception:
                continue
        return list(images)

    async def _extract_bsr(self, page: Any) -> tuple[Optional[int], str]:
        """提取 BSR 排名"""
        for selector in self.selectors["bsr"]:
            try:
                el = await page.query_selector(selector)
                if el:
                    text = await el.inner_text()
                    # 查找 "Best Sellers Rank" 或类似模式
                    if "best sellers" in text.lower() or "bestsellers" in text.lower():
                        # 提取数字和类别
                        match = re.search(r"#([\d,]+)\s*(?:in\s*([^\n(]+))", text, re.IGNORECASE)
                        if match:
                            rank = int(match.group(1).replace(",", ""))
                            category = match.group(2).strip() if match.group(2) else ""
                            return rank, category
            except Exception:
                continue
        return None, ""

    async def parse_from_html(self, html: str, asin: str) -> AmazonProduct:
        """从 HTML 解析（需要 Playwright 或 BeautifulSoup）"""
        # 此方法需要浏览器环境，返回空产品
        return AmazonProduct(asin=asin)


# 辅助函数：从 URL 提取 ASIN
def extract_asin(url: str) -> Optional[str]:
    """从 Amazon URL 提取 ASIN"""
    # ASIN 模式 (10位字母数字)
    patterns = [
        r"/([A-Z0-9]{10})(?:[/?]|$)",
        r"/dp/([A-Z0-9]{10})",
        r"/product/([A-Z0-9]{10})",
        r"/gp/product/([A-Z0-9]{10})",
        r"asin[=:]([A-Z0-9]{10})",
    ]

    for pattern in patterns:
        match = re.search(pattern, url, re.IGNORECASE)
        if match:
            return match.group(1).upper()

    return None


# 辅助函数：构建 Amazon URL
def build_amazon_url(asin: str, domain: str = "amazon.com") -> str:
    """构建 Amazon 产品 URL"""
    return f"https://www.{domain}/dp/{asin}"
