"""主问答系统"""

import os
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.table import Table
from dotenv import load_dotenv

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.faiss_store import FaissStore
from src.core.hybrid_retriever import HybridRetriever
from src.core.embeddings import EmbeddingService
from src.llm.glm_client import GLMClient

console = Console()


def load_config():
    """从 .env 文件加载配置"""
    load_dotenv()

    return {
        # Embedding 配置
        "embedding": {
            "model": os.getenv("EMBEDDING_MODEL", "embedding-3"),
            "dim": int(os.getenv("EMBEDDING_DIM", "1024")),
            "api_key": os.getenv("EMBEDDING_API_KEY", ""),
            "base_url": os.getenv("EMBEDDING_BASE_URL", ""),
        },
        # LLM 配置
        "llm": {
            "model": os.getenv("LLM_MODEL", "glm-4.5-air"),
            "temperature": float(os.getenv("LLM_TEMPERATURE", "0.3")),
            "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "2000")),
            "api_key": os.getenv("LLM_API_KEY", ""),
            "base_url": os.getenv("LLM_BASE_URL", ""),
        },
        # 检索配置
        "retrieval": {
            "bm25_k": int(os.getenv("RETRIEVAL_BM25_K", "10")),
            "vector_k": int(os.getenv("RETRIEVAL_VECTOR_K", "10")),
            "rrf_k": int(os.getenv("RETRIEVAL_RRF_K", "60")),
            "custom_dict_path": os.getenv("RETRIEVAL_CUSTOM_DICT_PATH", "data/dict/science_dict.txt"),
        },
    }


class QASystem:
    """问答系统"""

    def __init__(self):
        """初始化问答系统"""
        # 加载配置
        self.cfg = load_config()

        # 初始化组件
        embedding_cfg = self.cfg["embedding"]
        llm_cfg = self.cfg["llm"]
        retrieval_cfg = self.cfg["retrieval"]

        self.embedding_service = EmbeddingService(
            api_key=embedding_cfg.get("api_key") or None,
            base_url=embedding_cfg.get("base_url") or None,
            model=embedding_cfg["model"],
            dim=embedding_cfg["dim"],
        )

        self.llm_client = GLMClient(
            api_key=llm_cfg.get("api_key") or None,
            base_url=llm_cfg.get("base_url") or None,
            model=llm_cfg["model"],
            temperature=llm_cfg["temperature"],
            max_tokens=llm_cfg["max_tokens"],
        )

        # 加载向量库
        self.faiss_store = FaissStore(dimension=self.embedding_service.dimension)
        try:
            self.faiss_store.load()
        except FileNotFoundError:
            console.print("[bold yellow]警告：向量库不存在，请先运行构建命令[/bold yellow]")
            console.print("  命令：python src/cli.py build --paper <pdf_path>")
            self.faiss_store = None

        # 初始化检索器
        if self.faiss_store and self.faiss_store.num_vectors > 0:
            # 构建 BM25 索引
            all_texts = [m.get("text", "") for m in self.faiss_store.metadata]

            self.retriever = HybridRetriever(
                faiss_store=self.faiss_store,
                embedding_service=self.embedding_service,
                bm25_k=retrieval_cfg["bm25_k"],
                vector_k=retrieval_cfg["vector_k"],
                rrf_k=retrieval_cfg["rrf_k"],
                custom_dict_path=retrieval_cfg.get("custom_dict_path"),
            )
            self.retriever.build_bm25_index(all_texts)
        else:
            self.retriever = None

    def rag_query(self, query: str, top_k: int = 5) -> str:
        """
        RAG 问答

        Args:
            query: 用户问题
            top_k: 检索 top-k 结果

        Returns:
            回答
        """
        if not self.retriever:
            return "错误：向量库未构建，请先运行构建命令。"

        # 检索相关文档
        context = self.retriever.retrieve(query, top_k=top_k)

        # 显示检索结果
        self._show_retrieval_results(context)

        # 生成回答
        answer = self.llm_client.rag_chat(query, context)

        return answer

    def general_query(self, query: str) -> str:
        """
        通用问答

        Args:
            query: 用户问题

        Returns:
            回答
        """
        return self.llm_client.general_chat(query)

    def _show_retrieval_results(self, context: list) -> None:
        """
        显示检索结果

        Args:
            context: 检索结果列表（扁平化结构）
        """
        if not context:
            return

        table = Table(title="\n检索到的相关文档", show_header=True, header_style="bold blue")
        table.add_column("序号", style="dim", width=4)
        table.add_column("来源", style="cyan")
        table.add_column("页码", style="magenta")
        table.add_column("类型", style="yellow")
        table.add_column("相关度", style="green")

        for i, item in enumerate(context[:5], 1):
            # 新结构：扁平化字段
            source = item.get("source", "未知")
            page = item.get("page", 0)
            element_type = item.get("element_type", "text")
            score = item.get("display_score", item.get("retrieval_score", 0))

            # 简化来源显示
            source_short = Path(source).name if source and source != "未知" else "未知"

            table.add_row(str(i), source_short, str(page), element_type, f"{score:.2%}")

        console.print(table)


@click.command()
@click.option(
    "--mode",
    "-m",
    type=click.Choice(["rag", "general", "auto"]),
    default="auto",
    help="问答模式：rag=基于向量库，general=通用问答，auto=自动检测",
)
def main(mode: str):
    """
    知识向量库 LLM 问答助手

    示例：
        # RAG 模式
        python src/qa_system.py --mode rag

        # 通用模式
        python src/qa_system.py --mode general

        # 自动模式（默认）
        python src/qa_system.py
    """
    console.print(Panel.fit(
        "[bold blue]知识向量库 LLM 问答助手[/bold blue]\n"
        "输入问题开始对话，输入 'quit' 或 'exit' 退出\n"
        "输入 'mode: rag' 或 'mode: general' 切换模式",
        border_style="blue",
    ))

    # 初始化系统
    try:
        qa_system = QASystem()
    except Exception as e:
        console.print(f"[bold red]初始化失败：{e}[/bold red]")
        return

    current_mode = mode

    # 主循环
    while True:
        try:
            # 获取用户输入
            user_input = console.input("\n[bold cyan]问题[/bold cyan]: ").strip()

            if not user_input:
                continue

            # 退出命令
            if user_input.lower() in ["quit", "exit", "q"]:
                console.print("[bold yellow]再见！[/bold yellow]")
                break

            # 模式切换
            if user_input.lower() in ["mode: rag", "rag"]:
                current_mode = "rag"
                console.print("[bold green]已切换到 RAG 模式[/bold green]")
                continue
            if user_input.lower() in ["mode: general", "general"]:
                current_mode = "general"
                console.print("[bold green]已切换到通用模式[/bold green]")
                continue
            if user_input.lower() in ["mode: auto", "auto"]:
                current_mode = "auto"
                console.print("[bold green]已切换到自动模式[/bold green]")
                continue

            # 自动检测模式
            if current_mode == "auto":
                if qa_system.retriever and qa_system.faiss_store.num_vectors > 0:
                    current_mode = "rag"
                else:
                    current_mode = "general"

            # 执行问答
            console.print(f"\n[dim]（当前模式：{current_mode.upper()}）[/dim]")

            with console.status("[bold yellow]正在思考..."):
                if current_mode == "rag":
                    answer = qa_system.rag_query(user_input)
                else:
                    answer = qa_system.general_query(user_input)

            # 显示回答
            console.print(Panel(
                Markdown(answer),
                title="[bold green]回答[/bold green]",
                border_style="green",
            ))

        except KeyboardInterrupt:
            console.print("\n[bold yellow]再见！[/bold yellow]")
            break
        except Exception as e:
            console.print(f"\n[bold red]错误：{e}[/bold red]")


if __name__ == "__main__":
    main()
