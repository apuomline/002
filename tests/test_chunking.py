"""分块器测试"""

import pytest
from src.chunking.element_chunker import ElementChunker
from src.chunking.section_chunker import SectionChunker
from src.chunking.table_handler import TableHandler


class TestElementChunker:
    """元素分块器测试类"""

    def test_init(self):
        """测试初始化"""
        chunker = ElementChunker()
        assert chunker.min_size == 500
        assert chunker.max_size == 1000
        assert chunker.overlap == 100
        assert chunker.skip_formulas is True

    def test_is_formula(self):
        """测试公式检测"""
        chunker = ElementChunker()

        # LaTeX 块级公式
        assert chunker._is_formula("formula", r"$$\frac{a}{b}$$")
        # LaTeX 行内公式
        assert chunker._is_formula("formula", r"$\alpha + \beta$")
        # 类型判断
        assert chunker._is_formula("equation", "some text")
        # 非公式
        assert not chunker._is_formula("text", "This is plain text")

    def test_estimate_tokens(self):
        """测试 token 估算"""
        chunker = ElementChunker()

        # 中文文本
        chinese_tokens = chunker._estimate_tokens("这是一段中文文本")
        assert chinese_tokens > 0

        # 英文文本
        english_tokens = chunker._estimate_tokens("This is an English text")
        assert english_tokens > 0

    def test_chunk_empty_list(self):
        """测试空列表分块"""
        chunker = ElementChunker()
        result = chunker.chunk([])
        assert result == []

    def test_chunk_simple_text(self):
        """测试简单文本分块"""
        chunker = ElementChunker()
        elements = [
            {"text": "这是第一段文本。", "type": "text", "page": 1},
            {"text": "这是第二段文本。", "type": "text", "page": 1},
        ]
        result = chunker.chunk(elements)
        assert len(result) > 0

    def test_chunk_formula_filtering(self):
        """测试公式过滤"""
        chunker = ElementChunker(skip_formulas=True)
        elements = [
            {"text": "普通文本", "type": "text", "page": 1},
            {"text": r"$$\frac{a}{b}$$", "type": "formula", "page": 1},
            {"text": "更多普通文本", "type": "text", "page": 1},
        ]
        result = chunker.chunk(elements)
        # 公式应该被过滤掉
        assert all(r.get("element_type") != "formula" for r in result)


class TestSectionChunker:
    """章节分块器测试类"""

    def test_init(self):
        """测试初始化"""
        chunker = SectionChunker()
        assert chunker.section_patterns is not None

    def test_is_section_header(self):
        """测试章节标题检测"""
        chunker = SectionChunker()

        # 数字章节
        assert chunker._is_section_header("1. Introduction")
        # 中文章节
        assert chunker._is_section_header("第一章 绪论")
        # 英文论文结构
        assert chunker._is_section_header("Abstract")
        assert chunker._is_section_header("Conclusion")
        # 普通文本
        assert not chunker._is_section_header("This is a paragraph of text.")

    def test_extract_sections(self):
        """测试章节提取"""
        chunker = SectionChunker()
        elements = [
            {"text": "Abstract", "type": "text", "page": 1},
            {"text": "This is the abstract content.", "type": "text", "page": 1},
            {"text": "1. Introduction", "type": "text", "page": 2},
            {"text": "This is the introduction.", "type": "text", "page": 2},
        ]
        sections, non_sections = chunker.extract_sections(elements)
        assert len(sections) == 2
        assert len(non_sections) == 2


class TestTableHandler:
    """表格处理器测试类"""

    def test_init(self):
        """测试初始化"""
        handler = TableHandler()
        assert handler.max_rows == 20

    def test_is_table(self):
        """测试表格检测"""
        handler = TableHandler()

        # 类型判断
        assert handler._is_table("table", "some content")
        # Markdown 表格
        assert handler._is_table("text", "| Header | Header |")
        # 非表格
        assert not handler._is_table("text", "This is plain text")

    def test_extract_tables(self):
        """测试表格提取"""
        handler = TableHandler()
        elements = [
            {"text": "This is text.", "type": "text", "page": 1},
            {"text": "| A | B |\n|---|---|\n| 1 | 2 |", "type": "table", "page": 1},
            {"text": "More text.", "type": "text", "page": 1},
        ]
        tables, non_tables = handler.extract_tables(elements)
        assert len(tables) == 1
        assert len(non_tables) == 2
