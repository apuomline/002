"""检索器测试"""

import pytest
import numpy as np
from unittest.mock import Mock, patch
from src.core.faiss_store import FaissStore
from src.core.embeddings import EmbeddingService
from src.core.hybrid_retriever import HybridRetriever


class TestFaissStore:
    """FAISS 存储测试类"""

    def test_init(self):
        """测试初始化"""
        store = FaissStore(dimension=1024)
        assert store.dimension == 1024
        assert store.index is None
        assert store.metadata == []

    def test_create_index(self):
        """测试创建索引"""
        store = FaissStore(dimension=128)
        vectors = np.random.rand(10, 128).astype(np.float32)
        store.create_index(vectors)
        assert store.index is not None
        assert store.index.ntotal == 10

    def test_add_vectors(self):
        """测试添加向量"""
        store = FaissStore(dimension=128)
        vectors = np.random.rand(5, 128).astype(np.float32)
        metadata = [
            {"id": i, "text": f"Text {i}", "source": "test.pdf"}
            for i in range(5)
        ]
        store.add_vectors(vectors, metadata)
        assert store.num_vectors == 5
        assert len(store.metadata) == 5

    def test_search(self):
        """测试搜索"""
        store = FaissStore(dimension=128)
        vectors = np.random.rand(10, 128).astype(np.float32)
        metadata = [{"id": i, "text": f"Text {i}"} for i in range(10)]
        store.add_vectors(vectors, metadata)

        query_vector = vectors[0]
        ids, distances = store.search(query_vector, k=5)
        assert len(ids) <= 5
        assert len(distances) <= 5

    def test_get_metadata(self):
        """测试获取元数据"""
        store = FaissStore(dimension=128)
        vectors = np.random.rand(3, 128).astype(np.float32)
        metadata = [
            {"id": 0, "text": "A"},
            {"id": 1, "text": "B"},
            {"id": 2, "text": "C"},
        ]
        store.add_vectors(vectors, metadata)

        result = store.get_metadata([0, 2])
        assert len(result) == 2
        assert result[0]["text"] == "A"
        assert result[1]["text"] == "C"

    def test_save_and_load(self, tmp_path):
        """测试保存和加载"""
        index_path = tmp_path / "test.index"
        metadata_path = tmp_path / "test_metadata.json"

        store = FaissStore(
            index_path=str(index_path),
            metadata_path=str(metadata_path),
            dimension=128,
        )

        vectors = np.random.rand(5, 128).astype(np.float32)
        metadata = [{"id": i, "text": f"Text {i}"} for i in range(5)]
        store.add_vectors(vectors, metadata)
        store.save()

        # 加载
        store2 = FaissStore(
            index_path=str(index_path),
            metadata_path=str(metadata_path),
            dimension=128,
        )
        store2.load()
        assert store2.num_vectors == 5
        assert len(store2.metadata) == 5

    def test_clear(self, tmp_path):
        """测试清空"""
        index_path = tmp_path / "test.index"
        metadata_path = tmp_path / "test_metadata.json"

        store = FaissStore(
            index_path=str(index_path),
            metadata_path=str(metadata_path),
            dimension=128,
        )

        vectors = np.random.rand(5, 128).astype(np.float32)
        metadata = [{"id": i, "text": f"Text {i}"} for i in range(5)]
        store.add_vectors(vectors, metadata)
        store.save()

        store.clear()
        assert store.index is None
        assert store.metadata == []
        assert not index_path.exists()


class TestEmbeddingService:
    """Embedding 服务测试类"""

    @pytest.mark.skipif(
        not __import__("os").getenv("ZHIPUAI_API_KEY"),
        reason="ZHIPUAI_API_KEY 环境变量未设置",
    )
    def test_init(self):
        """测试初始化"""
        service = EmbeddingService(model="embedding-3", dim=1024)
        assert service.model == "embedding-3"
        assert service.dim == 1024

    @pytest.mark.skipif(
        not __import__("os").getenv("ZHIPUAI_API_KEY"),
        reason="ZHIPUAI_API_KEY 环境变量未设置",
    )
    def test_embed_text(self):
        """测试单个文本嵌入"""
        service = EmbeddingService(model="embedding-3", dim=1024)
        embedding = service.embed_text("测试文本")
        assert embedding.shape == (1024,)
        assert embedding.dtype == np.float32

    @pytest.mark.skipif(
        not __import__("os").getenv("ZHIPUAI_API_KEY"),
        reason="ZHIPUAI_API_KEY 环境变量未设置",
    )
    def test_embed_texts(self):
        """测试批量文本嵌入"""
        service = EmbeddingService(model="embedding-3", dim=1024)
        texts = ["文本一", "文本二", "文本三"]
        embeddings = service.embed_texts(texts)
        assert embeddings.shape == (3, 1024)
        assert embeddings.dtype == np.float32


class TestHybridRetriever:
    """混合检索器测试类"""

    def test_init(self):
        """测试初始化"""
        mock_store = Mock()
        mock_embedding = Mock()
        retriever = HybridRetriever(
            faiss_store=mock_store,
            embedding_service=mock_embedding,
            bm25_k=10,
            vector_k=10,
        )
        assert retriever.bm25_k == 10
        assert retriever.vector_k == 10

    def test_build_bm25_index(self):
        """测试构建 BM25 索引"""
        mock_store = Mock()
        mock_embedding = Mock()
        retriever = HybridRetriever(
            faiss_store=mock_store,
            embedding_service=mock_embedding,
        )
        documents = ["文档一", "文档二", "文档三"]
        retriever.build_bm25_index(documents)
        assert retriever.bm25 is not None
        assert len(retriever.tokenized_corpus) == 3

    def test_rrf_merge(self):
        """测试 RRF 合并"""
        bm25_results = [(0, 0.9), (1, 0.7), (2, 0.5)]
        vector_results = [(1, 0.8), (3, 0.6), (0, 0.4)]

        merged = HybridRetriever._rrf_merge(bm25_results, vector_results, k=60)
        assert len(merged) > 0
        # 检查结果是否按分数排序
        scores = [score for _, score in merged]
        assert scores == sorted(scores, reverse=True)
