"""端到端测试"""

import pytest
import numpy as np
from pathlib import Path
from unittest.mock import Mock, patch

from src.loaders.json_loader import JSONLoader
from src.chunking.element_chunker import ElementChunker
from src.chunking.section_chunker import SectionChunker
from src.chunking.table_handler import TableHandler
from src.core.faiss_store import FaissStore
from src.core.embeddings import EmbeddingService
from src.core.hybrid_retriever import HybridRetriever


@pytest.mark.skipif(
    not __import__("os").getenv("ZHIPUAI_API_KEY"),
    reason="ZHIPUAI_API_KEY 环境变量未设置",
)
class TestEndToEnd:
    """端到端测试类"""

    def test_full_pipeline_with_mock_embedding(self, tmp_path):
        """测试完整流程（使用模拟 Embedding）"""
        # 1. 准备测试数据
        test_elements = [
            {"text": "摘要内容", "type": "text", "page": 1, "source": "test.pdf"},
            {"text": "1. 引言", "type": "text", "page": 2, "source": "test.pdf"},
            {"text": "这是引言的内容。", "type": "text", "page": 2, "source": "test.pdf"},
            {"text": "2. 方法", "type": "text", "page": 3, "source": "test.pdf"},
            {"text": "这是方法的描述。", "type": "text", "page": 3, "source": "test.pdf"},
            {"text": r"$$E=mc^2$$", "type": "formula", "page": 4, "source": "test.pdf"},
            {"text": "3. 实验", "type": "text", "page": 5, "source": "test.pdf"},
        ]

        # 2. 分块处理
        element_chunker = ElementChunker(
            min_size=10,
            max_size=100,
            skip_formulas=True,
        )
        chunks = element_chunker.chunk(test_elements)
        assert len(chunks) > 0
        # 公式应该被过滤
        assert not any(c.get("element_type") == "formula" for c in chunks)

        # 3. 模拟 Embedding
        dim = 128
        num_chunks = len(chunks)
        mock_embeddings = np.random.rand(num_chunks, dim).astype(np.float32)

        # 4. 构建向量库
        index_path = tmp_path / "test.index"
        metadata_path = tmp_path / "test_metadata.json"

        faiss_store = FaissStore(
            index_path=str(index_path),
            metadata_path=str(metadata_path),
            dimension=dim,
        )

        metadata_list = []
        for i, chunk in enumerate(chunks):
            metadata_list.append({
                "id": i,
                "text": chunk.get("text", ""),
                "source": chunk.get("metadata", {}).get("source", ""),
                "page": chunk.get("metadata", {}).get("page", 0),
                "element_type": chunk.get("metadata", {}).get("type", "text"),
            })

        faiss_store.add_vectors(mock_embeddings, metadata_list)
        faiss_store.save()

        # 5. 加载并验证
        faiss_store2 = FaissStore(
            index_path=str(index_path),
            metadata_path=str(metadata_path),
            dimension=dim,
        )
        faiss_store2.load()
        assert faiss_store2.num_vectors == num_chunks

        # 6. 测试检索
        ids, distances = faiss_store2.search(mock_embeddings[0], k=3)
        assert len(ids) <= 3

        metadata_results = faiss_store2.get_metadata(ids)
        assert len(metadata_results) == len(ids)

    def test_retrieval_pipeline(self, tmp_path):
        """测试检索流程"""
        # 1. 创建测试向量库
        dim = 128
        num_docs = 10

        index_path = tmp_path / "test.index"
        metadata_path = tmp_path / "test_metadata.json"

        faiss_store = FaissStore(
            index_path=str(index_path),
            metadata_path=str(metadata_path),
            dimension=dim,
        )

        # 创建测试数据
        vectors = np.random.rand(num_docs, dim).astype(np.float32)
        metadata = [
            {
                "id": i,
                "text": f"这是第 {i} 个文档的内容，包含关键词深度学习。",
                "source": "test.pdf",
                "page": i,
                "element_type": "text",
            }
            for i in range(num_docs)
        ]

        faiss_store.add_vectors(vectors, metadata)
        faiss_store.save()

        # 2. 创建混合检索器
        mock_embedding = Mock()
        mock_embedding.embed_text = Mock(return_value=vectors[0])

        retriever = HybridRetriever(
            faiss_store=faiss_store,
            embedding_service=mock_embedding,
            bm25_k=5,
            vector_k=5,
        )

        # 3. 构建 BM25 索引
        all_texts = [m.get("text", "") for m in metadata]
        retriever.build_bm25_index(all_texts)

        # 4. 测试检索
        results = retriever.retrieve("深度学习", top_k=5)
        assert len(results) <= 5
        assert all("retrieval_score" in r for r in results)
        assert all("text" in r for r in results)
