"""GLM-4.5-air 客户端"""

import os
from typing import List, Dict, Any, Optional, Generator
from zhipuai import ZhipuAI


class GLMClient:
    """智谱 GLM-4.5-air 客户端"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: str = "glm-4.5-air",
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ):
        """
        初始化 GLM 客户端

        Args:
            api_key: 智谱 API Key，默认从环境变量 ZHIPUAI_API_KEY 读取
            base_url: API 基础 URL（如使用代理或私有部署）
            model: 模型名称
            temperature: 温度参数
            max_tokens: 最大生成 token 数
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
        self.temperature = temperature
        self.max_tokens = max_tokens

    def chat(
        self,
        messages: List[Dict[str, str]],
        stream: bool = False,
        **kwargs,
    ) -> str:
        """
        对话接口

        Args:
            messages: 消息列表，格式：[{"role": "user", "content": "..."}]
            stream: 是否使用流式输出
            **kwargs: 其他参数（覆盖默认值）

        Returns:
            模型响应文本
        """
        params = {
            "model": self.model,
            "messages": messages,
            "temperature": kwargs.get("temperature", self.temperature),
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
        }

        if stream:
            return self._chat_stream(params)
        else:
            response = self.client.chat.completions.create(**params)
            return response.choices[0].message.content

    def _chat_stream(
        self,
        params: Dict[str, Any],
    ) -> str:
        """
        流式对话

        Args:
            params: API 参数

        Returns:
            完整响应文本
        """
        full_response = ""
        for chunk in self.client.chat.completions.create(**params, stream=True):
            if chunk.choices[0].delta.content:
                content = chunk.choices[0].delta.content
                full_response += content
                print(content, end="", flush=True)

        print()  # 换行
        return full_response

    def rag_chat(
        self,
        query: str,
        context: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> str:
        """
        RAG 对话接口

        Args:
            query: 用户问题
            context: 检索到的上下文列表，每个元素包含 {text, source, page, ...}
            system_prompt: 系统提示词
            **kwargs: 其他参数

        Returns:
            模型响应
        """
        # 构建上下文文本
        context_text = self._build_context(context)

        # 默认系统提示词
        if system_prompt is None:
            system_prompt = """你是一个专业的科研论文问答助手。请根据检索到的相关文档内容回答用户问题。

回答要求：
1. 优先使用检索到的文档内容回答问题
2. 如果文档中没有相关信息，明确告知用户
3. 回答时注明引用来源（文档和页码）
4. 保持专业、准确的学术风格
5. 使用中文回答"""

        # 构建消息
        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": f"参考文档内容：\n\n{context_text}\n\n用户问题：{query}",
            },
        ]

        return self.chat(messages, **kwargs)

    def _build_context(
        self,
        context: List[Dict[str, Any]],
        max_contexts: int = 5,
    ) -> str:
        """
        构建上下文文本

        Args:
            context: 检索到的上下文列表（扁平化结构）
            max_contexts: 最大上下文数量

        Returns:
            格式化的上下文文本
        """
        if not context:
            return "未找到相关文档内容。"

        parts = []
        for i, item in enumerate(context[:max_contexts], 1):
            # 新结构：扁平化字段
            text = item.get("text", "")
            source = item.get("source", "")
            page = item.get("page", 0)
            score = item.get("display_score", item.get("retrieval_score", 0))

            part = f"[文档 {i}] (相关度: {score:.2%})\n"
            if source:
                part += f"来源：{source}"
                if page:
                    part += f" (第 {page} 页)"
                part += "\n"
            part += f"内容：{text}\n"
            parts.append(part)

        return "\n".join(parts)

    def general_chat(
        self,
        query: str,
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> str:
        """
        通用对话接口（不使用 RAG）

        Args:
            query: 用户问题
            system_prompt: 系统提示词
            **kwargs: 其他参数

        Returns:
            模型响应
        """
        if system_prompt is None:
            system_prompt = "你是一个有用的AI助手，擅长回答各类问题。"

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query},
        ]

        return self.chat(messages, **kwargs)
