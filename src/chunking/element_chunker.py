"""元素级分块器（公式过滤 + 流水线处理）"""

from typing import List, Dict, Any, Optional
import re


class ElementChunker:
    """元素级分块器，支持公式过滤和流水线处理"""

    def __init__(
        self,
        min_size: int = 500,
        max_size: int = 1000,
        overlap: int = 100,
        skip_formulas: bool = True,
    ):
        """
        初始化元素分块器

        Args:
            min_size: 最小块大小（token 数估计）
            max_size: 最大块大小
            overlap: 截断时的重叠大小（仅在超长截断时使用）
            skip_formulas: 是否过滤公式块
        """
        self.min_size = min_size
        self.max_size = max_size
        self.overlap = overlap
        self.skip_formulas = skip_formulas

    def _is_formula(self, element_type: str, text: str) -> bool:
        """
        判断是否为公式元素

        Args:
            element_type: 元素类型
            text: 元素文本

        Returns:
            是否为公式
        """
        # 类型判断
        formula_types = {"formula", "equation", "math"}
        if element_type.lower() in formula_types:
            return True

        # 内容判断（检测 LaTeX 模式）
        latex_patterns = [
            r"\\[a-zA-Z]+\{",  # LaTeX 命令
            r"\$\$[^$]+\$\$",  # 块级公式
            r"\$[^$]+\$",  # 行内公式
            r"\\begin\{equation\}",
            r"\\begin\{align\}",
        ]
        for pattern in latex_patterns:
            if re.search(pattern, text):
                return True

        return False

    def _estimate_tokens(self, text: str) -> int:
        """
        估算 token 数（粗略估计：中文约 1.5 字符/token，英文约 4 字符/token）

        Args:
            text: 输入文本

        Returns:
            估算的 token 数
        """
        chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
        other_chars = len(text) - chinese_chars

        return int(chinese_chars / 1.5 + other_chars / 4)

    def _split_long_text(self, text: str, max_size: int) -> List[str]:
        """
        分割超长文本（仅在截断时使用 overlap）

        Args:
            text: 输入文本
            max_size: 最大大小（token 数）

        Returns:
            分割后的文本列表
        """
        # 如果文本不长，直接返回
        if self._estimate_tokens(text) <= max_size:
            return [text]

        chunks = []
        remaining = text
        overlap_chars = self.overlap * 2  # 粗略转换：1 token ≈ 2 字符

        while len(remaining) > 0:
            # 计算切分位置（按字符数粗略估算）
            chunk_size = max_size * 2
            if len(remaining) <= chunk_size:
                chunks.append(remaining)
                break

            # 寻找合适的断点（句号、段落边界等）
            split_pos = chunk_size
            for delimiter in ["\n\n", "\n", "。", ". ", "! ", "? "]:
                pos = remaining.rfind(delimiter, 0, chunk_size + 100)
                if pos > chunk_size // 2:
                    split_pos = pos + len(delimiter)
                    break

            chunks.append(remaining[:split_pos])
            remaining = remaining[split_pos - overlap_chars:] if overlap_chars > 0 else remaining[split_pos:]

        return chunks

    def _merge_small_chunks(
        self,
        chunks: List[Dict[str, Any]],
        element_types: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        合并小块（仅合并同类型相邻元素）

        Args:
            chunks: 块列表
            element_types: 允许合并的元素类型列表

        Returns:
            合并后的块列表
        """
        if element_types is None:
            element_types = ["text", "paragraph", "section_header", "heading"]

        merged = []
        current_chunk: Optional[Dict[str, Any]] = None

        for chunk in chunks:
            chunk_type = chunk.get("element_type", "text")

            # 如果不是可合并类型，直接添加
            if chunk_type not in element_types:
                if current_chunk:
                    merged.append(current_chunk)
                    current_chunk = None
                merged.append(chunk)
                continue

            # 估算当前块大小
            chunk_size = self._estimate_tokens(chunk.get("text", ""))

            # 如果当前没有累积块，创建新的
            if current_chunk is None:
                if chunk_size < self.min_size:
                    current_chunk = chunk.copy()
                else:
                    merged.append(chunk)
                continue

            # 尝试合并
            current_size = self._estimate_tokens(current_chunk.get("text", ""))
            combined_size = current_size + chunk_size

            # 如果合并后不超过 max_size，则合并
            if combined_size <= self.max_size:
                current_chunk["text"] += "\n\n" + chunk.get("text", "")
                current_chunk["metadata"] = current_chunk.get("metadata", {})
                # 更新页码范围
                if "page" in chunk:
                    current_chunk["metadata"]["page_end"] = chunk["page"]
            else:
                # 无法合并，保存当前块并开始新块
                merged.append(current_chunk)
                if chunk_size < self.min_size:
                    current_chunk = chunk.copy()
                else:
                    current_chunk = None
                    merged.append(chunk)

        # 处理最后一个块
        if current_chunk:
            merged.append(current_chunk)

        return merged

    def chunk(
        self,
        elements: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        元素级分块（流水线处理）

        Args:
            elements: 元素列表，每个元素包含 {text, type, page, ...}

        Returns:
            分块后的列表
        """
        # 阶段 1: 元素级切分 + 公式过滤 + 垃圾内容过滤
        filtered_elements = []
        for element in elements:
            element_type = element.get("type", "text")
            text = element.get("text", "")

            # 过滤公式
            if self.skip_formulas and self._is_formula(element_type, text):
                continue

            # 过滤空元素
            if not text.strip():
                continue

            # 过滤太短的 section_header/heading（可能是垃圾内容）
            if element_type in ["section_header", "heading"]:
                # 跳过单个字符/数字的标题
                if len(text.strip()) < 10:
                    continue

            # 创建初始块
            chunk = {
                "text": text,
                "element_type": element_type,
                "page": element.get("page", 0),
                "metadata": {
                    "source": element.get("source", ""),
                    "type": element_type,
                    "page": element.get("page", 0),
                },
            }
            filtered_elements.append(chunk)

        # 阶段 2: 合并小块
        merged_chunks = self._merge_small_chunks(filtered_elements)

        # 阶段 3: 处理超长块（截断）
        final_chunks = []
        for chunk in merged_chunks:
            text = chunk.get("text", "")
            estimated_tokens = self._estimate_tokens(text)

            if estimated_tokens <= self.max_size:
                final_chunks.append(chunk)
            else:
                # 分割超长块
                split_texts = self._split_long_text(text, self.max_size)
                for i, split_text in enumerate(split_texts):
                    new_chunk = chunk.copy()
                    new_chunk["text"] = split_text
                    new_chunk["metadata"] = chunk.get("metadata", {}).copy()
                    new_chunk["metadata"]["chunk_index"] = i
                    new_chunk["metadata"]["total_chunks"] = len(split_texts)
                    final_chunks.append(new_chunk)

        return final_chunks
