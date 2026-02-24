"""
Data Export
数据导出 - 支持多种格式
"""

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel

try:
    import openpyxl
    from openpyxl import Workbook
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False


class ExportOptions(BaseModel):
    """导出选项"""
    format: str = "json"  # json, csv, xlsx
    include_images: bool = True
    include_bullet_points: bool = True
    flatten: bool = False  # 是否展平嵌套字段


class DataExporter:
    """数据导出器"""

    def __init__(self, output_dir: str = "data/exports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(
        self,
        data: list[dict] | list[Any],
        filename: Optional[str] = None,
        options: Optional[ExportOptions] = None,
    ) -> str:
        """导出数据"""
        options = options or ExportOptions()

        # 转换为字典列表
        if isinstance(data, list) and data:
            if hasattr(data[0], "to_dict"):
                data = [item.to_dict() for item in data]
            elif hasattr(data[0], "model_dump"):
                data = [item.model_dump() for item in data]
            elif isinstance(data[0], dict):
                pass
            else:
                raise ValueError("Data must be a list of dicts or objects with to_dict()")

        # 生成文件名
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"export_{timestamp}.{options.format}"

        filepath = self.output_dir / filename

        # 根据格式导出
        if options.format == "json":
            return self._export_json(data, filepath)
        elif options.format == "csv":
            return self._export_csv(data, filepath, options)
        elif options.format == "xlsx":
            return self._export_xlsx(data, filepath, options)
        else:
            raise ValueError(f"Unsupported format: {options.format}")

    def _export_json(self, data: list[dict], filepath: Path) -> str:
        """导出为 JSON"""
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return str(filepath)

    def _export_csv(
        self,
        data: list[dict],
        filepath: Path,
        options: ExportOptions,
    ) -> str:
        """导出为 CSV"""
        if not data:
            return str(filepath)

        # 展平嵌套结构
        flat_data = []
        for item in data:
            if options.flatten:
                flat_data.append(self._flatten_dict(item))
            else:
                # 将列表转换为字符串
                flat_data.append(self._serialize_dict(item))

        # 获取所有字段
        fieldnames = set()
        for item in flat_data:
            fieldnames.update(item.keys())
        fieldnames = sorted(fieldnames)

        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(flat_data)

        return str(filepath)

    def _export_xlsx(
        self,
        data: list[dict],
        filepath: Path,
        options: ExportOptions,
    ) -> str:
        """导出为 Excel"""
        if not OPENPYXL_AVAILABLE:
            raise ImportError("openpyxl required: pip install openpyxl")

        if not data:
            return str(filepath)

        wb = Workbook()
        ws = wb.active
        ws.title = "Products"

        # 展平数据
        flat_data = []
        for item in data:
            if options.flatten:
                flat_data.append(self._flatten_dict(item))
            else:
                flat_data.append(self._serialize_dict(item))

        # 获取字段
        fieldnames = sorted(set().union(*[d.keys() for d in flat_data]))

        # 写入表头
        for col, field in enumerate(fieldnames, 1):
            ws.cell(row=1, column=col, value=field)

        # 写入数据
        for row, item in enumerate(flat_data, 2):
            for col, field in enumerate(fieldnames, 1):
                value = item.get(field, "")
                # 将列表转换为逗号分隔字符串
                if isinstance(value, list):
                    value = ", ".join(str(v) for v in value)
                ws.cell(row=row, column=col, value=value)

        wb.save(filepath)
        return str(filepath)

    def _flatten_dict(self, d: dict, parent_key: str = "", sep: str = "_") -> dict:
        """展平嵌套字典"""
        items = []
        for k, v in d.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            if isinstance(v, dict):
                items.extend(self._flatten_dict(v, new_key, sep=sep).items())
            elif isinstance(v, list):
                # 将列表转换为字符串
                items.append((new_key, ", ".join(str(i) for i in v)))
            else:
                items.append((new_key, v))
        return dict(items)

    def _serialize_dict(self, d: dict) -> dict:
        """序列化字典（处理列表等复杂类型）"""
        result = {}
        for k, v in d.items():
            if isinstance(v, list):
                result[k] = ", ".join(str(i) for i in v)
            elif isinstance(v, dict):
                result[k] = json.dumps(v)
            else:
                result[k] = v
        return result

    def export_products(
        self,
        products: list[Any],
        format: str = "json",
        filename: Optional[str] = None,
    ) -> str:
        """导出产品列表（便捷方法）"""
        options = ExportOptions(format=format)
        return self.export(products, filename, options)

    def export_to_pandas(
        self,
        data: list[dict] | list[Any],
    ) -> Any:
        """导出为 pandas DataFrame"""
        if not PANDAS_AVAILABLE:
            raise ImportError("pandas required: pip install pandas")

        # 转换为字典列表
        if isinstance(data, list) and data:
            if hasattr(data[0], "to_dict"):
                data = [item.to_dict() for item in data]
            elif hasattr(data[0], "model_dump"):
                data = [item.model_dump() for item in data]

        # 展平嵌套结构
        flat_data = [self._flatten_dict(d) for d in data]

        return pd.DataFrame(flat_data)
