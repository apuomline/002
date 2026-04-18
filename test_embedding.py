#!/usr/bin/env python3
"""测试 Embedding 生成"""

import sys
import os
sys.path.insert(0, "/home/apu/project/AgentCodes/002")

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

from src.loaders.pdf_loader import PDFLoader
from src.chunking.element_chunker import ElementChunker
from src.chunking.section_chunker import SectionChunker
from src.chunking.table_handler import TableHandler
from src.core.embeddings import EmbeddingService

print("=" * 50)
print("测试 Embedding 生成")
print("=" * 50)

try:
    # 1. 初始化 Embedding 服务
    print("\n步骤 1: 初始化 Embedding 服务...")
    embedding_service = EmbeddingService(
        api_key=os.getenv("EMBEDDING_API_KEY"),
        base_url=os.getenv("EMBEDDING_BASE_URL"),
        model=os.getenv("EMBEDDING_MODEL", "embedding-3"),
        dim=int(os.getenv("EMBEDDING_DIM", "1024")),
    )
    print(f"✓ Embedding 服务已初始化")
    print(f"  模型: {embedding_service.model}")
    print(f"  维度: {embedding_service.dimension}")

    # 2. 加载和分块
    print("\n步骤 2: 加载 PDF 和分块...")
    loader = PDFLoader(output_dir="data/json_output")
    elements = loader.load("data/papers/3D-transunet.pdf")

    table_handler = TableHandler()
    tables, non_table_elements = table_handler.extract_tables(elements)

    section_chunker = SectionChunker()
    sections, non_section_elements = section_chunker.extract_sections(non_table_elements)

    element_chunker = ElementChunker(
        min_size=500,
        max_size=1000,
        overlap=100,
        skip_formulas=True,
    )
    element_chunks = element_chunker.chunk(non_section_elements)

    all_chunks = []
    all_chunks.extend(tables)
    all_chunks.extend(sections)
    all_chunks.extend(element_chunks)

    print(f"✓ 共 {len(all_chunks)} 个块")

    # 3. 生成 Embedding（只测试前 5 个）
    print("\n步骤 3: 生成 Embedding (测试前 5 个块)...")
    test_texts = [chunk.get("text", "") for chunk in all_chunks[:5]]
    embeddings = embedding_service.embed_texts(test_texts, batch_size=5)

    print(f"✓ 生成 {len(embeddings)} 个向量")
    print(f"  向量形状: {embeddings.shape}")
    print(f"  数据类型: {embeddings.dtype}")

    # 4. 验证向量
    print("\n步骤 4: 验证向量...")
    print(f"  第一个向量范围: [{embeddings[0].min():.4f}, {embeddings[0].max():.4f}]")
    print(f"  向量范数: {float(__import__('numpy').linalg.norm(embeddings[0])):.4f}")

    print("\n" + "=" * 50)
    print("✓ Embedding 测试成功！")
    print("=" * 50)

except Exception as e:
    print(f"\n✗ 错误: {e}")
    import traceback
    traceback.print_exc()
