"""混合检索：BM25 + 向量语义检索"""

import os
from typing import List, Dict, Any, Optional
from pathlib import Path
import jieba
import numpy as np
from rank_bm25 import BM25Okapi

from .faiss_store import FaissStore
from .embeddings import EmbeddingService


class HybridRetriever:
    """混合检索器：BM25 + 向量检索 + RRF 合并"""

    def __init__(
        self,
        faiss_store: FaissStore,
        embedding_service: EmbeddingService,
        bm25_k: int = 10,
        vector_k: int = 10,
        rrf_k: int = 60,
        custom_dict_path: Optional[str] = None,
    ):
        """
        初始化混合检索器

        Args:
            faiss_store: FAISS 向量库
            embedding_service: Embedding 服务
            bm25_k: BM25 返回 top-k
            vector_k: 向量检索返回 top-k
            rrf_k: RRF 合并参数
            custom_dict_path: 自定义分词词典路径
        """
        self.faiss_store = faiss_store
        self.embedding_service = embedding_service
        self.bm25_k = bm25_k
        self.vector_k = vector_k
        self.rrf_k = rrf_k

        # 加载自定义词典
        if custom_dict_path and Path(custom_dict_path).exists():
            jieba.load_userdict(custom_dict_path)

        # BM25 索引
        self.bm25: Optional[BM25Okapi] = None
        self.tokenized_corpus: List[List[str]] = []

    def build_bm25_index(self, documents: List[str]) -> None:
        """
        构建 BM25 索引

        Args:
            documents: 文档列表
        """
        # 中文分词
        self.tokenized_corpus = [list(jieba.cut(doc)) for doc in documents]
        self.bm25 = BM25Okapi(self.tokenized_corpus)

    def _bm25_search(self, query: str) -> List[tuple[int, float]]:
        """
        BM25 检索

        Args:
            query: 查询文本

        Returns:
            [(doc_id, score), ...]
        """
        if self.bm25 is None:
            return []

        # 分词
        tokenized_query = list(jieba.cut(query))
        scores = self.bm25.get_scores(tokenized_query)

        # Top-k
        top_indices = np.argsort(scores)[::-1][: self.bm25_k]
        results = [(int(i), float(scores[i])) for i in top_indices if scores[i] > 0]

        return results

    def _vector_search(self, query: str) -> List[tuple[int, float]]:
        """
        向量检索

        Args:
            query: 查询文本

        Returns:
            [(doc_id, score), ...]
        """
        query_vector = self.embedding_service.embed_text(query)
        ids, distances = self.faiss_store.search(query_vector, k=self.vector_k)

        # 将 L2 距离转换为相似度分数（距离越小，分数越高）
        results = [
            (int(id_), 1.0 / (1.0 + distance)) for id_, distance in zip(ids, distances)
        ]

        return results

    @staticmethod
    def _rrf_merge(
        bm25_results: List[tuple[int, float]],
        vector_results: List[tuple[int, float]],
        k: int = 60,
    ) -> List[tuple[int, float]]:
        """
        RRF (Reciprocal Rank Fusion) 合并结果

        Args:
            bm25_results: [(doc_id, score), ...]
            vector_results: [(doc_id, score), ...]
            k: RRF 参数

        Returns:
            [(doc_id, merged_score), ...]
        """
        # 构建 doc_id -> rank 映射
        bm25_ranks = {doc_id: 1 / (k + rank) for rank, (doc_id, _) in enumerate(bm25_results)}
        vector_ranks = {
            doc_id: 1 / (k + rank) for rank, (doc_id, _) in enumerate(vector_results)
        }

        # 合并分数
        merged_scores: Dict[int, float] = {}
        for doc_id, score in bm25_ranks.items():
            merged_scores[doc_id] = merged_scores.get(doc_id, 0) + score
        for doc_id, score in vector_ranks.items():
            merged_scores[doc_id] = merged_scores.get(doc_id, 0) + score

        # 排序
        sorted_results = sorted(merged_scores.items(), key=lambda x: x[1], reverse=True)

        return sorted_results

    def retrieve(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        混合检索

        Args:
            query: 查询文本
            top_k: 返回 top-k 结果

        Returns:
            包含元数据的结果列表
        """
        # BM25 检索
        bm25_results = self._bm25_search(query)

        # 向量检索
        vector_results = self._vector_search(query)

        # RRF 合并
        merged_results = self._rrf_merge(bm25_results, vector_results, k=self.rrf_k)

        # 取 top-k 并获取元数据
        top_ids = [doc_id for doc_id, _ in merged_results[:top_k]]
        metadata_list = self.faiss_store.get_metadata(top_ids)

        # 添加检索分数
        results = []
        for metadata, (doc_id, score) in zip(metadata_list, merged_results[:top_k]):
            results.append({**metadata, "retrieval_score": float(score)})

        return results
