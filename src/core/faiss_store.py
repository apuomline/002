"""FAISS 向量库管理（含元数据并行存储）"""

import os
import json
import pickle
from typing import List, Dict, Any, Optional
from pathlib import Path
import numpy as np
import faiss


class FaissStore:
    """FAISS 向量库，支持元数据并行存储"""

    def __init__(
        self,
        index_path: str = "data/faiss.index",
        metadata_path: str = "data/metadata.json",
        dimension: int = 1024,
    ):
        """
        初始化 FAISS 存储

        Args:
            index_path: FAISS 索引文件路径
            metadata_path: 元数据 JSON 文件路径
            dimension: 向量维度
        """
        self.index_path = Path(index_path)
        self.metadata_path = Path(metadata_path)
        self.dimension = dimension

        # 创建目录
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.metadata_path.parent.mkdir(parents=True, exist_ok=True)

        # FAISS 索引
        self.index: Optional[faiss.Index] = None
        # 元数据存储：List[Dict]
        self.metadata: List[Dict[str, Any]] = []

        # 如果已存在索引，加载它
        if self.index_path.exists():
            self.load()

    def create_index(self, vectors: np.ndarray) -> None:
        """
        创建新的 FAISS 索引

        Args:
            vectors: 向量矩阵，shape=(n, dim)
        """
        n, dim = vectors.shape
        assert dim == self.dimension, f"维度不匹配：期望 {self.dimension}，实际 {dim}"

        # 使用 L2 距离的 IndexFlatL2
        self.index = faiss.IndexFlatL2(self.dimension)
        self.index.add(vectors.astype(np.float32))

    def add_vectors(
        self,
        vectors: np.ndarray,
        metadata: List[Dict[str, Any]],
    ) -> None:
        """
        添加向量和元数据

        Args:
            vectors: 向量矩阵，shape=(n, dim)
            metadata: 元数据列表，每个元素包含 {text, source, page, element_type, ...}
        """
        if self.index is None:
            self.create_index(vectors)
        else:
            self.index.add(vectors.astype(np.float32))

        # 添加元数据
        self.metadata.extend(metadata)

    def search(
        self,
        query_vector: np.ndarray,
        k: int = 10,
    ) -> tuple[List[int], List[float]]:
        """
        搜索最相似的向量

        Args:
            query_vector: 查询向量，shape=(dim,)
            k: 返回 top-k 结果

        Returns:
            (ids, distances): ID 列表和距离列表
        """
        if self.index is None:
            raise ValueError("索引未创建，请先添加向量")

        query_vector = query_vector.reshape(1, -1).astype(np.float32)
        distances, indices = self.index.search(query_vector, k)

        # 过滤掉无效结果（FAISS 返回 -1 表示无结果）
        valid_mask = indices[0] >= 0
        valid_indices = indices[0][valid_mask]
        valid_distances = distances[0][valid_mask]

        return valid_indices.tolist(), valid_distances.tolist()

    def get_metadata(self, ids: List[int]) -> List[Dict[str, Any]]:
        """
        根据 ID 获取元数据

        Args:
            ids: FAISS 索引 ID 列表（对应 metadata 列表的索引）

        Returns:
            元数据列表（长度与 ids 相同，无效 ID 返回空字典）
        """
        result = []
        for i in ids:
            if 0 <= i < len(self.metadata):
                result.append(self.metadata[i])
            else:
                # 返回空字典保持长度一致，调用方可检测缺失
                result.append({})
        return result

    def save(self) -> None:
        """保存索引和元数据"""
        if self.index is None:
            raise ValueError("索引未创建，无法保存")

        # 保存 FAISS 索引
        faiss.write_index(self.index, str(self.index_path))

        # 保存元数据
        with open(self.metadata_path, "w", encoding="utf-8") as f:
            json.dump(self.metadata, f, ensure_ascii=False, indent=2)

    def load(self) -> None:
        """加载索引和元数据"""
        if not self.index_path.exists():
            raise FileNotFoundError(f"索引文件不存在：{self.index_path}")

        # 加载 FAISS 索引
        self.index = faiss.read_index(str(self.index_path))

        # 加载元数据
        if self.metadata_path.exists():
            with open(self.metadata_path, "r", encoding="utf-8") as f:
                self.metadata = json.load(f)
        else:
            self.metadata = []

    @property
    def num_vectors(self) -> int:
        """返回向量数量"""
        if self.index is None:
            return 0
        return self.index.ntotal

    def clear(self) -> None:
        """清空索引和元数据"""
        self.index = None
        self.metadata = []
        if self.index_path.exists():
            self.index_path.unlink()
        if self.metadata_path.exists():
            self.metadata_path.unlink()
