"""
Database Storage
数据库存储 - SQLite 实现
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel


class ProductData(BaseModel):
    """产品数据"""
    asin: str
    title: str
    price: Optional[float] = None
    currency: str = "USD"
    rating: Optional[float] = None
    reviews_count: int = 0
    availability: str = "unknown"
    stock_message: str = ""
    bullet_points: list[str] = []
    description: str = ""
    images: list[str] = []
    main_image: str = ""
    bsr: Optional[int] = None
    bsr_category: str = ""
    url: str = ""
    domain: str = "amazon.com"
    scraped_at: Optional[datetime] = None
    created_at: datetime = None

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None,
        }


class Database:
    """SQLite 数据库"""

    def __init__(self, path: str | Path = "data/amazon_scraper.db"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None

    def connect(self) -> None:
        """连接数据库"""
        self._conn = sqlite3.connect(
            self.path,
            check_same_thread=False,
        )
        self._conn.row_factory = sqlite3.Row
        self._create_tables()

    def close(self) -> None:
        """关闭数据库"""
        if self._conn:
            self._conn.close()
            self._conn = None

    def _create_tables(self) -> None:
        """创建表"""
        cursor = self._conn.cursor()

        # 产品表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                asin TEXT PRIMARY KEY,
                title TEXT,
                price REAL,
                currency TEXT DEFAULT 'USD',
                rating REAL,
                reviews_count INTEGER DEFAULT 0,
                availability TEXT DEFAULT 'unknown',
                stock_message TEXT,
                bullet_points TEXT,
                description TEXT,
                images TEXT,
                main_image TEXT,
                bsr INTEGER,
                bsr_category TEXT,
                url TEXT,
                domain TEXT DEFAULT 'amazon.com',
                scraped_at TEXT,
                created_at TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 产品历史表（价格追踪）
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS product_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                asin TEXT,
                field TEXT,
                old_value TEXT,
                new_value TEXT,
                changed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (asin) REFERENCES products (asin)
            )
        """)

        # 任务表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                name TEXT,
                status TEXT DEFAULT 'pending',
                priority TEXT DEFAULT 'normal',
                created_at TEXT,
                started_at TEXT,
                completed_at TEXT,
                result TEXT,
                error TEXT,
                retry_count INTEGER DEFAULT 0,
                batch_id TEXT
            )
        """)

        # 索引
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_products_domain
            ON products (domain)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_products_scraped_at
            ON products (scraped_at)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_tasks_status
            ON tasks (status)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_history_asin
            ON product_history (asin)
        """)

        self._conn.commit()

    def save_product(self, product: ProductData) -> bool:
        """保存产品"""
        cursor = self._conn.cursor()

        # 检查是否已存在
        existing = cursor.execute(
            "SELECT asin, price FROM products WHERE asin = ?",
            (product.asin,),
        ).fetchone()

        data = {
            "asin": product.asin,
            "title": product.title,
            "price": product.price,
            "currency": product.currency,
            "rating": product.rating,
            "reviews_count": product.reviews_count,
            "availability": product.availability,
            "stock_message": product.stock_message,
            "bullet_points": json.dumps(product.bullet_points),
            "description": product.description,
            "images": json.dumps(product.images),
            "main_image": product.main_image,
            "bsr": product.bsr,
            "bsr_category": product.bsr_category,
            "url": product.url,
            "domain": product.domain,
            "scraped_at": product.scraped_at.isoformat() if product.scraped_at else None,
        }

        if existing:
            # 更新并记录变化
            old_price = existing["price"]
            cursor.execute("""
                UPDATE products SET
                    title = :title,
                    price = :price,
                    currency = :currency,
                    rating = :rating,
                    reviews_count = :reviews_count,
                    availability = :availability,
                    stock_message = :stock_message,
                    bullet_points = :bullet_points,
                    description = :description,
                    images = :images,
                    main_image = :main_image,
                    bsr = :bsr,
                    bsr_category = :bsr_category,
                    url = :url,
                    domain = :domain,
                    scraped_at = :scraped_at,
                    updated_at = CURRENT_TIMESTAMP
                WHERE asin = :asin
            """, data)

            # 记录价格变化
            if old_price != product.price:
                self._add_history(
                    product.asin,
                    "price",
                    str(old_price) if old_price else None,
                    str(product.price) if product.price else None,
                )
        else:
            # 插入新产品
            data["created_at"] = datetime.now().isoformat()
            cursor.execute("""
                INSERT INTO products (
                    asin, title, price, currency, rating, reviews_count,
                    availability, stock_message, bullet_points, description,
                    images, main_image, bsr, bsr_category, url, domain,
                    scraped_at, created_at
                ) VALUES (
                    :asin, :title, :price, :currency, :rating, :reviews_count,
                    :availability, :stock_message, :bullet_points, :description,
                    :images, :main_image, :bsr, :bsr_category, :url, :domain,
                    :scraped_at, :created_at
                )
            """, data)

        self._conn.commit()
        return True

    def get_product(self, asin: str) -> Optional[ProductData]:
        """获取产品"""
        cursor = self._conn.cursor()
        row = cursor.execute(
            "SELECT * FROM products WHERE asin = ?",
            (asin,),
        ).fetchone()

        if row is None:
            return None

        return self._row_to_product(row)

    def get_products(
        self,
        domain: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[ProductData]:
        """获取产品列表"""
        cursor = self._conn.cursor()

        query = "SELECT * FROM products"
        params = []

        if domain:
            query += " WHERE domain = ?"
            params.append(domain)

        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = cursor.execute(query, params).fetchall()
        return [self._row_to_product(row) for row in rows]

    def _row_to_product(self, row: sqlite3.Row) -> ProductData:
        """将数据库行转换为产品对象"""
        return ProductData(
            asin=row["asin"],
            title=row["title"] or "",
            price=row["price"],
            currency=row["currency"] or "USD",
            rating=row["rating"],
            reviews_count=row["reviews_count"] or 0,
            availability=row["availability"] or "unknown",
            stock_message=row["stock_message"] or "",
            bullet_points=json.loads(row["bullet_points"]) if row["bullet_points"] else [],
            description=row["description"] or "",
            images=json.loads(row["images"]) if row["images"] else [],
            main_image=row["main_image"] or "",
            bsr=row["bsr"],
            bsr_category=row["bsr_category"] or "",
            url=row["url"] or "",
            domain=row["domain"] or "amazon.com",
            scraped_at=datetime.fromisoformat(row["scraped_at"]) if row["scraped_at"] else None,
            created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else None,
        )

    def _add_history(
        self,
        asin: str,
        field: str,
        old_value: Optional[str],
        new_value: Optional[str],
    ) -> None:
        """添加历史记录"""
        cursor = self._conn.cursor()
        cursor.execute("""
            INSERT INTO product_history (asin, field, old_value, new_value)
            VALUES (?, ?, ?, ?)
        """, (asin, field, old_value, new_value))
        self._conn.commit()

    def get_price_history(self, asin: str) -> list[dict]:
        """获取价格历史"""
        cursor = self._conn.cursor()
        rows = cursor.execute("""
            SELECT * FROM product_history
            WHERE asin = ? AND field = 'price'
            ORDER BY changed_at DESC
        """, (asin,)).fetchall()

        return [
            {
                "field": row["field"],
                "old_value": row["old_value"],
                "new_value": row["new_value"],
                "changed_at": row["changed_at"],
            }
            for row in rows
        ]

    def delete_product(self, asin: str) -> bool:
        """删除产品"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM products WHERE asin = ?", (asin,))
        cursor.execute("DELETE FROM product_history WHERE asin = ?", (asin,))
        self._conn.commit()
        return cursor.rowcount > 0

    def search_products(
        self,
        query: str,
        limit: int = 100,
    ) -> list[ProductData]:
        """搜索产品"""
        cursor = self._conn.cursor()
        pattern = f"%{query}%"
        rows = cursor.execute("""
            SELECT * FROM products
            WHERE title LIKE ? OR asin LIKE ?
            ORDER BY created_at DESC
            LIMIT ?
        """, (pattern, pattern, limit)).fetchall()

        return [self._row_to_product(row) for row in rows]

    def get_stats(self) -> dict:
        """获取数据库统计"""
        cursor = self._conn.cursor()

        total = cursor.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        by_domain = cursor.execute("""
            SELECT domain, COUNT(*) as count
            FROM products
            GROUP BY domain
        """).fetchall()

        return {
            "total_products": total,
            "by_domain": {row["domain"]: row["count"] for row in by_domain},
            "db_size_bytes": self.path.stat().st_size if self.path.exists() else 0,
        }
