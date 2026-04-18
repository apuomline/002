"""Embedding-3 服务封装"""

import os
from typing import List, Optional
from zhipuai import ZhipuAI
import numpy as np


class EmbeddingService:
    """智谱 Embedding-3 服务"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: str = "embedding-3",
        dim: int = 1024,
    ):
        """
        初始化 Embedding 服务

        Args:
            api_key: 智谱 API Key，默认从环境变量 ZHIPUAI_API_KEY 读取
            base_url: API 基础 URL（如使用代理或私有部署）
            model: Embedding 模型名称
            dim: 向量维度，支持 512/1024/2048
        """
        self.api_key = api_key or os.getenv("ZHIPUAI_API_KEY")
        if not self.api_key:
            raise ValueError("ZHIPUAI_API_KEY 环境变量未设置")

        # 初始化客户端，支持自定义 base_url
        client_kwargs = {"api_key": self.api_key}
        if base_url:
            client_kwargs["base_url"] = base_url

        self.client = ZhipuAI(**client_kwargs)
        self.model = model
        self.dim = dim

    def embed_text(self, text: str) -> np.ndarray:
        """
        对单个文本生成 Embedding

        Args:
            text: 输入文本

        Returns:
            向量数组，shape=(dim,)
        """
        response = self.client.embeddings.create(
            model=self.model,
            input=text,
            encoding_format="float",
        )
        return np.array(response.data[0].embedding, dtype=np.float32)

    def embed_texts(self, texts: List[str], batch_size: int = 10) -> np.ndarray:
        """
        批量生成 Embedding

        Args:
            texts: 输入文本列表
            batch_size: 批处理大小

        Returns:
            向量矩阵，shape=(len(texts), dim)
        """
        embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            response = self.client.embeddings.create(
                model=self.model,
                input=batch,
                encoding_format="float",
            )
            batch_embeddings = [item.embedding for item in response.data]
            embeddings.extend(batch_embeddings)

        return np.array(embeddings, dtype=np.float32)

    @property
    def dimension(self) -> int:
        """返回向量维度"""
        return self.dim
