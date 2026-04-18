"""表格处理器（表格单独分块）"""

from typing import List, Dict, Any, Optional
import pandas as pd
import re


class TableHandler:
    """表格处理器，将表格单独分块并保持结构"""

    def __init__(self, max_rows: int = 20):
        """
        初始化表格处理器

        Args:
            max_rows: 表格最大行数，超过则分块
        """
        self.max_rows = max_rows

    def _is_table(self, element_type: str, text: str) -> bool:
        """
        判断是否为表格元素

        Args:
            element_type: 元素类型
            text: 元素文本

        Returns:
            是否为表格
        """
        # 类型判断
        table_types = {"table", "tabular"}
        if element_type.lower() in table_types:
            return True

        # 内容判断（检测表格模式）
        table_patterns = [
            r"^\|.*\|$",  # Markdown 表格
            r"^[\+\-]+\+[\+\-]+",  # ASCII 表格
        ]
        for pattern in table_patterns:
            if re.match(pattern, text.strip()):
                return True

        return False

    def _parse_table(
        self,
        table_text: str,
    ) -> Optional[List[Dict[str, Any]]]:
        """
        解析表格文本为结构化数据

        Args:
            table_text: 表格文本

        Returns:
            解析后的表格块列表
        """
        try:
            # 尝试用 pandas 读取 Markdown 表格
            if "|" in table_text:
                # 分割行
                lines = [line.strip() for line in table_text.strip().split("\n") if line.strip()]
                # 过滤分隔线
                data_lines = [line for line in lines if not re.match(r"^\|[\s\:\-]+\|$", line)]

                if data_lines:
                    # 解析为列表
                    rows = []
                    for line in data_lines:
                        cells = [cell.strip() for cell in line.split("|")]
                        cells = [c for c in cells if c]  # 移除空单元格
                        if cells:
                            rows.append(cells)

                    if rows and len(rows) > 1:
                        headers = rows[0]
                        data = rows[1:]

                        # 分块处理（如果表格太大）
                        chunks = []
                        for i in range(0, len(data), self.max_rows):
                            chunk_data = data[i : i + self.max_rows]

                            # 构建 Markdown 格式
                            markdown_lines = []
                            markdown_lines.append("| " + " | ".join(headers) + " |")
                            markdown_lines.append("|" + "|".join(["---"] * len(headers)) + "|")
                            for row in chunk_data:
                                # 补齐缺失列
                                padded_row = row + [""] * (len(headers) - len(row))
                                markdown_lines.append("| " + " | ".join(padded_row[: len(headers)]) + " |")

                            chunks.append({
                                "text": "\n".join(markdown_lines),
                                "element_type": "table",
                                "metadata": {
                                    "row_count": len(chunk_data),
                                    "col_count": len(headers),
                                    "headers": headers,
                                    "chunk_index": i // self.max_rows,
                                    "total_chunks": (len(data) + self.max_rows - 1) // self.max_rows,
                                },
                            })

                        return chunks

        except Exception as e:
            # 解析失败，返回原始文本
            pass

        # 兜底：返回原始文本作为一个块
        return [{
            "text": table_text,
            "element_type": "table",
            "metadata": {
                "raw": True,
            },
        }]

    def extract_tables(
        self,
        elements: List[Dict[str, Any]],
    ) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        提取表格和非表格元素

        Args:
            elements: 元素列表

        Returns:
            (表格列表, 非表格元素列表)
        """
        tables = []
        non_tables = []

        for element in elements:
            element_type = element.get("type", "text")
            text = element.get("text", "")

            if self._is_table(element_type, text):
                # 解析表格
                parsed_tables = self._parse_table(text)
                if parsed_tables:
                    for table in parsed_tables:
                        table["page"] = element.get("page", 0)
                        table["metadata"]["source"] = element.get("source", "")
                        table["metadata"]["page"] = element.get("page", 0)
                        tables.append(table)
                else:
                    # 解析失败，作为普通文本处理
                    non_tables.append(element)
            else:
                non_tables.append(element)

        return tables, non_tables

    def chunk_tables(
        self,
        tables: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        对表格列表进行最终处理

        Args:
            tables: 表格列表

        Returns:
            处理后的表格块列表
        """
        result = []
        for table in tables:
            # 确保每个表格都有必要的元数据
            if "metadata" not in table:
                table["metadata"] = {}
            table["metadata"]["element_type"] = "table"
            result.append(table)
        return result
