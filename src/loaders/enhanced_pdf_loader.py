"""增强的 PDF 加载器（带备用解析器）"""

import os
import json
from typing import List, Dict, Any, Optional
from pathlib import Path
from opendataloader_pdf import convert
import PyPDF2
import pdfplumber


class EnhancedPDFLoader:
    """增强的 PDF 加载器，支持多解析器 fallback"""

    def __init__(self, output_dir: str = "data/json_output"):
        """
        初始化增强 PDF 加载器

        Args:
            output_dir: JSON 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def load(
        self,
        pdf_path: str,
        extract_tables: bool = True,
        extract_images: bool = False,
        preferred_parser: str = "opendataloader",
    ) -> List[Dict[str, Any]]:
        """
        加载 PDF 并解析为元素列表（支持 fallback）

        Args:
            pdf_path: PDF 文件路径
            extract_tables: 是否提取表格
            extract_images: 是否提取图片
            preferred_parser: 首选解析器 (opendataloader/pypdf2/pdfplumber)

        Returns:
            元素列表，每个元素包含 {text, type, page, bbox, ...}
        """
        if not Path(pdf_path).exists():
            raise FileNotFoundError(f"PDF 文件不存在：{pdf_path}")

        # 按优先级尝试解析器（OpenDataLoader 优先）
        parsers = [
            ("opendataloader", self._parse_with_opendataloader),
            ("pdfplumber", self._parse_with_pdfplumber),
            ("pypdf2", self._parse_with_pypdf2),
        ]

        # 尝试每个解析器
        last_error = None
        for parser_name, parser_func in parsers:
            try:
                print(f"  尝试使用 {parser_name} 解析器...")
                elements = parser_func(pdf_path, extract_tables, extract_images)
                if elements:
                    print(f"  ✓ {parser_name} 解析成功，共 {len(elements)} 个元素")
                    return elements
            except Exception as e:
                last_error = e
                print(f"  ✗ {parser_name} 解析失败: {str(e)[:100]}")
                continue

        # 所有解析器都失败
        raise RuntimeError(f"所有解析器都失败。最后错误: {last_error}")

    def _parse_with_opendataloader(
        self,
        pdf_path: str,
        extract_tables: bool = True,
        extract_images: bool = False,
    ) -> List[Dict[str, Any]]:
        """使用 OpenDataLoader 解析（明确禁用 OCR）"""
        formats = ["json"]
        if extract_images:
            formats.append("markdown-with-images")

        convert(
            input_path=pdf_path,
            output_dir=str(self.output_dir),
            format=formats,
            hybrid="off",  # 明确禁用 OCR 混合模式
            quiet=True,
        )

        # 读取生成的 JSON 文件
        pdf_name = Path(pdf_path).stem
        json_path = self.output_dir / f"{pdf_name}.json"

        if not json_path.exists():
            json_files = list(self.output_dir.glob("*.json"))
            if json_files:
                json_path = json_files[0]
            else:
                raise FileNotFoundError(f"未找到生成的 JSON 文件")

        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        return self._parse_opendataloader_result(data, pdf_path)

    def _parse_opendataloader_result(
        self,
        result: Any,
        source: str,
    ) -> List[Dict[str, Any]]:
        """解析 OpenDataLoader 返回的结果"""
        elements = []

        if isinstance(result, dict):
            kids = result.get("kids", [])
        elif isinstance(result, list):
            kids = result
        else:
            raise ValueError(f"未知的返回格式：{type(result)}")

        for element in kids:
            text = element.get("content", "")
            if not text:
                continue

            page_num = element.get("page number", 0)
            element_type = element.get("type", "text")
            bbox = element.get("bounding box", [])

            elements.append({
                "text": text,
                "type": element_type,
                "page": page_num,
                "bbox": bbox,
                "source": source,
                "metadata": {
                    "id": element.get("id"),
                    "font": element.get("font"),
                    "font_size": element.get("font size"),
                    "heading_level": element.get("heading level"),
                    "level": element.get("level"),
                },
            })

        return elements

    def _parse_with_pdfplumber(
        self,
        pdf_path: str,
        extract_tables: bool = True,
        extract_images: bool = False,
    ) -> List[Dict[str, Any]]:
        """使用 pdfplumber 解析（备用方案）"""
        elements = []

        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                # 提取文本
                text = page.extract_text()
                if text:
                    # 按段落分割
                    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
                    for para in paragraphs:
                        elements.append({
                            "text": para,
                            "type": "paragraph",
                            "page": page_num,
                            "bbox": [],
                            "source": pdf_path,
                            "metadata": {"parser": "pdfplumber"},
                        })

                # 提取表格
                if extract_tables:
                    tables = page.extract_tables()
                    for table in tables:
                        if table and len(table) > 1:
                            # 转换为 Markdown 格式
                            lines = []
                            for row in table:
                                cells = [str(cell) if cell else "" for cell in row]
                                lines.append("| " + " | ".join(cells) + " |")

                            elements.append({
                                "text": "\n".join(lines),
                                "type": "table",
                                "page": page_num,
                                "bbox": [],
                                "source": pdf_path,
                                "metadata": {"parser": "pdfplumber"},
                            })

        return elements

    def _parse_with_pypdf2(
        self,
        pdf_path: str,
        extract_tables: bool = True,
        extract_images: bool = False,
    ) -> List[Dict[str, Any]]:
        """使用 PyPDF2 解析（最后备用方案）"""
        elements = []

        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)

            for page_num, page in enumerate(pdf_reader.pages, 1):
                # 提取文本
                text = page.extract_text()
                if text:
                    # 简单分割
                    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
                    for para in paragraphs:
                        if len(para) > 20:  # 过滤短行
                            elements.append({
                                "text": para,
                                "type": "paragraph",
                                "page": page_num,
                                "bbox": [],
                                "source": pdf_path,
                                "metadata": {"parser": "pypdf2"},
                            })

        return elements


# 向后兼容：保留原有的 PDFLoader 类
from .pdf_loader import PDFLoader
