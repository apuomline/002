#!/usr/bin/env python3
"""测试有问题的 PDF 文件"""

import sys
import os
sys.path.insert(0, "/home/apu/project/AgentCodes/002")

# 设置更大的 Java 栈空间
os.environ['JAVA_OPTS'] = '-Xss4m'

from src.loaders.enhanced_pdf_loader import EnhancedPDFLoader

print("=" * 60)
print("测试有问题的 PDF 文件")
print("=" * 60)

# 创建增强加载器
loader = EnhancedPDFLoader(output_dir="data/json_output")

problematic_files = [
    'data/papers/MEW-UNet.pdf',
    'data/papers/MedNeXt.pdf',
    'data/papers/TransAttUnet.pdf',
]

for pdf_path in problematic_files:
    print(f"\n处理: {pdf_path}")
    print("-" * 60)

    try:
        # 测试不同的解析器
        for preferred_parser in ["opendataloader", "pdfplumber", "pypdf2"]:
            print(f"\n使用首选解析器: {preferred_parser}")
            try:
                elements = loader.load(
                    pdf_path,
                    preferred_parser=preferred_parser,
                    extract_tables=True,
                )
                print(f"✓ 成功！解析到 {len(elements)} 个元素")

                # 显示前 3 个元素
                if elements:
                    print("\n前 3 个元素:")
                    for i, elem in enumerate(elements[:3], 1):
                        content_preview = elem['text'][:80].replace('\n', ' ')
                        print(f"  {i}. [{elem['type']}] 页{elem['page']}: {content_preview}...")

                break  # 成功后不需要尝试其他解析器

            except Exception as e:
                print(f"✗ {preferred_parser} 失败: {str(e)[:100]}")
                continue

    except Exception as e:
        print(f"✗ 所有解析器都失败: {e}")

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)
