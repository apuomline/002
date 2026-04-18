#!/usr/bin/env python3
"""测试问答系统"""

import sys
sys.path.insert(0, "/home/apu/project/AgentCodes/002")

import os
from dotenv import load_dotenv
load_dotenv()

from src.qa_system import QASystem

print("=" * 50)
print("测试问答系统")
print("=" * 50)

try:
    # 初始化系统
    print("\n初始化问答系统...")
    qa_system = QASystem()

    # 测试 RAG 查询
    print("\n" + "=" * 50)
    print("测试 RAG 查询")
    print("=" * 50)

    query = "What is 3D TransUNet?"
    print(f"\n问题: {query}")

    answer = qa_system.rag_query(query, top_k=3)

    print(f"\n回答:\n{answer}")

    # 测试通用查询
    print("\n" + "=" * 50)
    print("测试通用查询")
    print("=" * 50)

    query2 = "What is the capital of France?"
    print(f"\n问题: {query2}")

    answer2 = qa_system.general_query(query2)

    print(f"\n回答:\n{answer2}")

    print("\n" + "=" * 50)
    print("✓ 测试完成！")
    print("=" * 50)

except Exception as e:
    print(f"\n✗ 错误: {e}")
    import traceback
    traceback.print_exc()
