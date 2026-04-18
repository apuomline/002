"""
章节分块器（最终生产级版本）

设计原则：
1. 职责分离：标题识别只看格式特征，脏数据过滤在主流程兜底。
2. 防丢防截：Preamble 兜底 + 单段落超长强制切句。
3. 格式统一：输出严格的 {"text": ..., "metadata": ...} 结构。
"""

from typing import List, Dict, Any
import re


class SectionChunker:
    """章节分块器，保持章节边界完整性，并控制最大块长度"""

    def __init__(self, max_chunk_chars: int = 1200):
        self.max_chunk_chars = max_chunk_chars

        # 章节标题正则模式（纯粹的格式特征，绝不包含黑名单词汇）
        self.section_patterns = [
            # --- 中文编号 ---
            r"^(第[一二三四五六七八九十百]+[章节部编篇])",
            r"^[一二三四五六七八九十]+[、．.\s].+",
            r"^（[一二三四五六七八九十]+）.+",
            # --- 阿拉伯数字编号 ---
            r"^\d+(\.\d+)*[)\s．.]\s*.+",
            r"^§\s*\d+",
            # --- 英文论文结构（使用 \b 防止匹配到 Abstractly 等词）---
            r"^(Abstract|Introduction|Related\s*Work|Method(?:ology)?|"
            r"Experiment(?:s)?|Results?|Discussion|Conclusion"
            r"|References?|Acknowledgements?|Appendix)\b",
            # --- 中文论文结构 ---
            r"^(摘要|引言|相关工作|方法|实验|结果|讨论|结论|参考文献|致谢|附录)",
            # --- 全大写标题 ---
            r"^[A-Z][A-Z\s]{2,}$",
            # --- 罗马数字 ---
            r"^[IVXLCDM]+\.\s+[A-Z]",
        ]

        # 主流程兜底：游离垃圾文本的格式特征（用于直接丢弃，而非排除标题）
        self.garbage_patterns = [
            r"^(PREPRINT|DRAFT|CONFIDENTIAL)\b.*\d{4}",  # PREPRINT 2023 1
            r"^\*?.*@\S+\.\S+$",  # 独立的邮箱行
            r"^(Corresponding\s*author|Equal\s*contribution)",  # 常见作者声明
        ]

    def _is_section_header(self, text: str) -> bool:
        """判断是否为章节标题（纯格式判断，保持绝对纯洁）"""
        text = text.strip()

        # 长度过滤
        if len(text) < 3 or len(text) > 150:
            return False

        # 过滤纯数字或纯符号
        if text.isdigit() or all(c in '0123456789.()[]－-+=%' for c in text):
            return False

        # 过滤包含大量数字的内容（表格数据/坐标轴）
        digit_count = sum(1 for c in text if c.isdigit())
        if len(text) > 10 and digit_count / len(text) > 0.4:
            return False

        # 过滤公式片段
        if '∞' in text or '−∞' in text or '\\frac' in text or '\\sum' in text:
            return False

        # 匹配标题格式
        for pattern in self.section_patterns:
            if re.match(pattern, text, re.IGNORECASE):
                return True

        return False

    def _create_chunk(self, text: str, title: str, base_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """构造标准化的 chunk"""
        prefix = f"[{title}]\n" if title and title != "Preamble" else ""
        return {
            "text": prefix + text,
            "metadata": {
                **base_metadata,
                "section_title": title,
                "chunk_type": "section_chunk",
            }
        }

    def _split_long_text(self, text: str, title: str, base_metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """对超长章节按段落切分，防御单段落超长按句子切分"""
        if len(text) <= self.max_chunk_chars:
            return [self._create_chunk(text, title, base_metadata)]

        chunks = []
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        current_buffer = ""

        for para in paragraphs:
            # 防御：单段落超长强制按中英文句号切分
            if len(para) > self.max_chunk_chars:
                if current_buffer:
                    chunks.append(self._create_chunk(current_buffer, title, base_metadata))
                    current_buffer = ""

                sentences = re.split(r'(?<=[。！？.!?])\s*', para)
                for sent in sentences:
                    if not sent.strip():
                        continue
                    if len(current_buffer) + len(sent) > self.max_chunk_chars and current_buffer:
                        chunks.append(self._create_chunk(current_buffer, title, base_metadata))
                        current_buffer = sent
                    else:
                        current_buffer = current_buffer + sent if current_buffer else sent
                continue

            # 正常段落拼接
            if len(current_buffer) + len(para) > self.max_chunk_chars and current_buffer:
                chunks.append(self._create_chunk(current_buffer, title, base_metadata))
                current_buffer = para
            else:
                current_buffer = f"{current_buffer}\n\n{para}" if current_buffer else para

        if current_buffer:
            chunks.append(self._create_chunk(current_buffer, title, base_metadata))

        return chunks

    def chunk_by_sections(self, elements: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """按章节分块（对外主方法）"""
        final_chunks = []
        current_title = None
        current_buffer = ""
        current_meta = {}

        for element in elements:
            # 1. 上游标签过滤
            if element.get("type") in ["header", "footer", "page_number"]:
                continue

            text = element.get("text", "").strip()
            if not text:
                continue

            # 2. 兜底防御：用格式特征真正丢弃游离的垃圾文本（而不是返回 False）
            is_garbage = any(re.match(p, text, re.IGNORECASE) for p in self.garbage_patterns)
            if is_garbage:
                continue

            # 3. 章节边界处理
            if self._is_section_header(text):
                if current_buffer.strip():
                    final_chunks.extend(
                        self._split_long_text(current_buffer, current_title, current_meta)
                    )

                current_title = text
                current_buffer = ""
                current_meta = {
                    "source": element.get("source", ""),
                    "page_start": element.get("page", 0),
                    "page_end": element.get("page", 0),
                }
            else:
                # 4. Preamble 兜底
                if current_title is None:
                    current_title = "Preamble"
                    current_meta = {
                        "source": element.get("source", ""),
                        "page_start": element.get("page", 0),
                        "page_end": element.get("page", 0),
                    }

                # 5. 累积正文
                current_buffer += "\n\n" + text
                current_meta["page_end"] = element.get("page", 0)

        # 处理尾部剩余
        if current_buffer.strip():
            final_chunks.extend(
                self._split_long_text(current_buffer, current_title, current_meta)
            )

        return final_chunks
