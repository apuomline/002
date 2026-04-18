#!/usr/bin/env python3
"""测试 PDF 解析"""

import sys
sys.path.insert(0, "/home/apu/project/AgentCodes/002")

from src.loaders.pdf_loader import PDFLoader

# 测试解析
loader = PDFLoader(output_dir="data/json_output")

# 选择一个 PDF 文件进行测试
pdf_path = "data/papers/3D-transunet.pdf"

try:
    print(f"正在解析: {pdf_path}")
    elements = loader.load(pdf_path)

    print(f"\n解析结果:")
    print(f"  总元素数: {len(elements)}")

    if elements:
        print(f"\n前 5 个元素:")
        for i, elem in enumerate(elements[:5], 1):
            print(f"  {i}. 类型={elem['type']}, 页码={elem['page']}")
            print(f"     内容: {elem['text'][:100]}...")
    else:
        print("  警告: 没有解析到任何元素")

except Exception as e:
    print(f"错误: {e}")
    import traceback
    traceback.print_exc()
