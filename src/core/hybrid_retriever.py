"""混合检索：BM25 + 向量语义检索 (修复版)"""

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
        self.faiss_store = faiss_store
        self.embedding_service = embedding_service
        self.bm25_k = bm25_k
        self.vector_k = vector_k
        self.rrf_k = rrf_k

        if custom_dict_path and Path(custom_dict_path).exists():
            jieba.load_userdict(custom_dict_path)

        self.bm25: Optional[BM25Okapi] = None
        self.tokenized_corpus: List[List[str]] = []

    def build_bm25_index(self, documents: List[str]) -> None:
        """构建 BM25 索引 (注意：documents顺序必须与存入FAISS的顺序完全一致)"""
        self.tokenized_corpus = [list(jieba.cut(doc)) for doc in documents]
        self.bm25 = BM25Okapi(self.tokenized_corpus)

    def _bm25_search(self, query: str) -> List[tuple[int, float]]:
        """BM25 检索"""
        if self.bm25 is None:
            return []

        tokenized_query = list(jieba.cut(query))
        scores = self.bm25.get_scores(tokenized_query)

        # 🔥 性能优化：使用 argpartition 替代 argsort，避免全量排序
        if len(scores) <= self.bm25_k:
            top_indices = np.argsort(scores)[::-1]
        else:
            # 找到前 k 大的索引（不保证有序），然后仅对这 k 个排序
            top_k_unsorted = np.argpartition(scores, -self.bm25_k)[-self.bm25_k:]
            top_indices = top_k_unsorted[np.argsort(scores[top_k_unsorted])[::-1]]

        results = [(int(i), float(scores[i])) for i in top_indices if scores[i] > 0]
        return results

    def _vector_search(self, query: str) -> List[tuple[int, float]]:
        """向量检索"""
        query_vector = self.embedding_service.embed_text(query)
        ids, distances = self.faiss_store.search(query_vector, k=self.vector_k)

        # 将 L2 距离转换为相似度分数（仅用于后续可能的权重计算，RRF中其实只用rank）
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
        RRF 合并 (写得很标准，只看排名不看绝对分数)
        """
        bm25_ranks = {doc_id: 1 / (k + rank) for rank, (doc_id, _) in enumerate(bm25_results)}
        vector_ranks = {
            doc_id: 1 / (k + rank) for rank, (doc_id, _) in enumerate(vector_results)
        }

        merged_scores: Dict[int, float] = {}
        for doc_id, score in bm25_ranks.items():
            merged_scores[doc_id] = merged_scores.get(doc_id, 0) + score
        for doc_id, score in vector_ranks.items():
            merged_scores[doc_id] = merged_scores.get(doc_id, 0) + score

        sorted_results = sorted(merged_scores.items(), key=lambda x: x[1], reverse=True)
        return sorted_results

    def retrieve(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        混合检索

        Returns:
            每个结果包含:
            - doc_id: 文档 ID
            - text: 文本内容
            - source: 来源文件
            - page: 页码
            - element_type: 元素类型
            - retrieval_score: 原始 RRF 分数
            - display_score: 归一化后的展示分数 (0-1)
        """
        bm25_results = self._bm25_search(query)
        vector_results = self._vector_search(query)
        merged_results = self._rrf_merge(bm25_results, vector_results, k=self.rrf_k)

        # 取前 top_k 个结果
        top_results = merged_results[:top_k]
        top_ids = [doc_id for doc_id, _ in top_results]

        # 获取元数据（FAISS 返回的 ID 直接对应 metadata 列表的索引）
        metadata_list = self.faiss_store.get_metadata(top_ids)

        # 计算归一化分数（用于展示）
        scores = [score for _, score in top_results]
        max_score = max(scores) if scores else 1.0
        min_score = min(scores) if scores else 0.0

        results = []
        for idx, (doc_id, rrf_score) in enumerate(top_results):
            # 元数据列表按相同顺序返回，直接用索引获取
            meta = metadata_list[idx] if idx < len(metadata_list) else {}

            # 检查元数据是否有效
            if not meta.get("text"):
                print(f"Warning: 元数据无效! doc_id={doc_id}, meta={meta}")

            # 归一化分数到 0-1
            if max_score > min_score:
                norm_score = (rrf_score - min_score) / (max_score - min_score)
            else:
                norm_score = 1.0

            results.append({
                "doc_id": doc_id,
                "text": meta.get("text", ""),
                "source": meta.get("source", "未知"),
                "page": meta.get("page", 0),
                "element_type": meta.get("element_type", "text"),
                "retrieval_score": round(rrf_score, 4),
                "display_score": round(norm_score, 2),
            })

        return results
