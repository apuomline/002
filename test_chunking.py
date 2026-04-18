#!/usr/bin/env python3
"""测试分块功能"""

import sys
sys.path.insert(0, "/home/apu/project/AgentCodes/002")

from src.loaders.pdf_loader import PDFLoader
from src.chunking.element_chunker import ElementChunker
from src.chunking.section_chunker import SectionChunker
from src.chunking.table_handler import TableHandler

print("=" * 50)
print("测试 PDF 解析和分块流程")
print("=" * 50)

# 1. 加载 PDF
print("\n步骤 1: 加载 PDF...")
loader = PDFLoader(output_dir="data/json_output")
elements = loader.load("data/papers/3D-transunet.pdf")
print(f"✓ 加载完成，共 {len(elements)} 个元素")

# 2. 提取表格
print("\n步骤 2: 提取表格...")
table_handler = TableHandler()
tables, non_table_elements = table_handler.extract_tables(elements)
print(f"✓ 提取到 {len(tables)} 个表格")
print(f"  剩余 {len(non_table_elements)} 个非表格元素")

# 3. 提取章节
print("\n步骤 3: 提取章节...")
section_chunker = SectionChunker()
sections, non_section_elements = section_chunker.extract_sections(non_table_elements)
print(f"✓ 提取到 {len(sections)} 个章节")
if sections:
    print("  章节标题:")
    for sec in sections[:5]:
        print(f"    - {sec['text'][:50]}...")
print(f"  剩余 {len(non_section_elements)} 个非章节元素")

# 4. 元素分块
print("\n步骤 4: 元素分块...")
element_chunker = ElementChunker(
    min_size=500,
    max_size=1000,
    overlap=100,
    skip_formulas=True,
)
element_chunks = element_chunker.chunk(non_section_elements)
print(f"✓ 生成 {len(element_chunks)} 个文本块")

# 5. 合并所有块
print("\n步骤 5: 合并所有块...")
all_chunks = []
all_chunks.extend(tables)
all_chunks.extend(sections)
all_chunks.extend(element_chunks)
print(f"✓ 共 {len(all_chunks)} 个块")

# 6. 显示示例
print("\n" + "=" * 50)
print("前 3 个块示例:")
print("=" * 50)
for i, chunk in enumerate(all_chunks[:3], 1):
    print(f"\n块 {i}:")
    print(f"  类型: {chunk.get('element_type', 'unknown')}")
    print(f"  页码: {chunk.get('page', 0)}")
    print(f"  内容: {chunk.get('text', '')[:150]}...")

print("\n" + "=" * 50)
print("测试完成！")
print("=" * 50)
