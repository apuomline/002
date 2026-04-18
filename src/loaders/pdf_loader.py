"""PDF 加载器（使用 OpenDataLoader，支持 fallback）"""

import os
import json
from typing import List, Dict, Any, Optional
from pathlib import Path
from opendataloader_pdf import convert


class PDFLoader:
    """PDF 加载器，使用 OpenDataLoader 解析，支持 fallback 到备用解析器"""

    def __init__(self, output_dir: str = "data/json_output"):
        """
        初始化 PDF 加载器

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
    ) -> List[Dict[str, Any]]:
        """
        加载 PDF 并解析为元素列表

        优先使用 OpenDataLoader，失败后自动 fallback 到 pdfplumber

        Args:
            pdf_path: PDF 文件路径
            extract_tables: 是否提取表格
            extract_images: 是否提取图片

        Returns:
            元素列表，每个元素包含 {text, type, page, bbox, ...}
        """
        if not Path(pdf_path).exists():
            raise FileNotFoundError(f"PDF 文件不存在：{pdf_path}")

        # 检查 Java 环境
        if not self._check_java():
            raise RuntimeError(
                "未检测到 Java 环境。OpenDataLoader 需要 Java 11+，"
                "请确保已安装 JDK 并配置在 PATH 中。"
            )

        # 优先尝试 OpenDataLoader
        try:
            return self._parse_with_opendataloader(pdf_path, extract_tables, extract_images)
        except Exception as e:
            print(f"  ⚠ OpenDataLoader 解析失败: {str(e)[:100]}")
            print(f"  → 尝试使用 pdfplumber 备用解析器...")
            return self._parse_with_pdfplumber(pdf_path, extract_tables)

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

        return self._parse_result(data, pdf_path)

    def _parse_result(
        self,
        result: Any,
        source: str,
    ) -> List[Dict[str, Any]]:
        """
        解析 OpenDataLoader 返回的结果

        Args:
            result: OpenDataLoader 返回结果
            source: 源文件路径

        Returns:
            标准化的元素列表
        """
        elements = []

        # OpenDataLoader 返回的是扁平化的 JSON 结构
        if isinstance(result, dict):
            kids = result.get("kids", [])
        elif isinstance(result, list):
            kids = result
        else:
            raise ValueError(f"未知的返回格式：{type(result)}")

        for element in kids:
            # 提取文本内容
            text = element.get("content", "")
            if not text:
                continue

            # 提取页码
            page_num = element.get("page number", 0)

            # 提取元素类型
            element_type = element.get("type", "text")

            # 提取边界框
            bbox = element.get("bounding box", [])

            # 标准化元素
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
    ) -> List[Dict[str, Any]]:
        """使用 pdfplumber 解析（备用方案）"""
        import pdfplumber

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

    def _check_java(self) -> bool:
        """
        检查 Java 环境

        Returns:
            是否检测到 Java
        """
        try:
            result = os.system("java -version > /dev/null 2>&1")
            return result == 0
        except Exception:
            return False

    def load_batch(
        self,
        pdf_paths: List[str],
        **kwargs,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        批量加载 PDF

        Args:
            pdf_paths: PDF 文件路径列表
            **kwargs: 传递给 load() 的其他参数

        Returns:
            {pdf_path: elements} 映射
        """
        results = {}

        for pdf_path in pdf_paths:
            try:
                elements = self.load(pdf_path, **kwargs)
                results[pdf_path] = elements
            except Exception as e:
                print(f"警告：加载 {pdf_path} 失败：{e}")
                results[pdf_path] = []

        return results
