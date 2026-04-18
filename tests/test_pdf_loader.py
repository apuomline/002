"""PDF 加载器测试"""

import pytest
from pathlib import Path
from src.loaders.pdf_loader import PDFLoader


class TestPDFLoader:
    """PDF 加载器测试类"""

    def test_init(self):
        """测试初始化"""
        loader = PDFLoader()
        assert loader.output_dir.exists()

    def test_check_java(self):
        """测试 Java 环境检测"""
        loader = PDFLoader()
        has_java = loader._check_java()
        # 如果测试失败，说明没有安装 Java
        assert isinstance(has_java, bool)

    @pytest.mark.skipif(
        not Path("data/papers").exists(),
        reason="测试数据目录不存在",
    )
    def test_load_pdf(self):
        """测试加载 PDF"""
        loader = PDFLoader()
        # 获取第一个 PDF 文件
        pdf_files = list(Path("data/papers").glob("*.pdf"))
        if not pdf_files:
            pytest.skip("没有可用的测试 PDF 文件")

        pdf_path = str(pdf_files[0])
        elements = loader.load(pdf_path)

        assert isinstance(elements, list)
        if elements:
            assert "text" in elements[0]
            assert "type" in elements[0]
            assert "page" in elements[0]
