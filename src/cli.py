"""统一命令行入口（建库流程）"""

import os
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from dotenv import load_dotenv

from src.loaders.pdf_loader import PDFLoader
from src.loaders.json_loader import JSONLoader
from src.chunking.element_chunker import ElementChunker
from src.chunking.section_chunker import SectionChunker
from src.chunking.table_handler import TableHandler
from src.core.embeddings import EmbeddingService
from src.core.faiss_store import FaissStore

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
        # 分块配置
        "chunking": {
            "min_size": int(os.getenv("CHUNKING_MIN_SIZE", "500")),
            "max_size": int(os.getenv("CHUNKING_MAX_SIZE", "1000")),
            "overlap": int(os.getenv("CHUNKING_OVERLAP", "100")),
            "skip_formulas": os.getenv("CHUNKING_SKIP_FORMULAS", "true").lower() == "true",
        },
        # 其他配置
        "json_output_dir": os.getenv("JSON_OUTPUT_DIR", "data/json_output"),
    }


@click.group()
def cli():
    """知识向量库 LLM 问答助手 - 命令行工具"""
    pass


@cli.command()
@click.option(
    "--paper",
    "-p",
    type=click.Path(exists=True),
    help="PDF 论文路径（单个文件）",
)
@click.option(
    "--paper-dir",
    "-d",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    help="PDF 论文目录（批量处理）",
)
@click.option(
    "--output-dir",
    "-o",
    default=None,
    help="JSON 输出目录（默认使用环境变量）",
)
@click.option(
    "--append",
    is_flag=True,
    help="追加到现有向量库（而非覆盖）",
)
@click.option(
    "--limit",
    "-l",
    type=int,
    default=None,
    help="限制处理的 PDF 数量（用于快速测试）",
)
def build(paper: Optional[str], paper_dir: Optional[str], output_dir: Optional[str], append: bool, limit: Optional[int]):
    """
    构建向量库（解析 PDF + 分块 + 向量化）

    示例：
        # 单个文件
        python src/cli.py build --paper data/papers/paper.pdf

        # 批量处理整个目录
        python src/cli.py build --paper-dir data/papers/

        # 追加到现有向量库
        python src/cli.py build --paper data/papers/new.pdf --append

        # 限制处理数量（快速测试）
        python src/cli.py build --paper-dir data/papers/ --limit 3
    """
    # 检查参数
    if not paper and not paper_dir:
        raise click.BadParameter("必须指定 --paper 或 --paper-dir 参数")
    if paper and paper_dir:
        raise click.BadParameter("--paper 和 --paper-dir 不能同时使用")

    console.print(f"[bold blue]开始构建向量库...[/bold blue]")

    # 加载配置
    cfg = load_config()
    output_dir = output_dir or cfg["json_output_dir"]

    # 初始化组件
    embedding_cfg = cfg["embedding"]
    chunking_cfg = cfg["chunking"]

    embedding_service = EmbeddingService(
        api_key=embedding_cfg.get("api_key") or None,
        base_url=embedding_cfg.get("base_url") or None,
        model=embedding_cfg["model"],
        dim=embedding_cfg["dim"],
    )

    # 检查现有向量库（用于显示模式信息）
    existing_vectors = 0
    temp_store = FaissStore(dimension=embedding_service.dim)
    if temp_store.index_path.exists():
        try:
            temp_store.load()
            existing_vectors = temp_store.num_vectors
        except:
            pass

    element_chunker = ElementChunker(
        min_size=chunking_cfg["min_size"],
        max_size=chunking_cfg["max_size"],
        overlap=chunking_cfg["overlap"],
        skip_formulas=chunking_cfg["skip_formulas"],
    )

    section_chunker = SectionChunker()
    table_handler = TableHandler()

    try:
        # 收集 PDF 文件
        pdf_files = []
        if paper:
            pdf_files.append(Path(paper))
        elif paper_dir:
            pdf_dir = Path(paper_dir)
            pdf_files = sorted(pdf_dir.glob("*.pdf"))
            if not pdf_files:
                console.print(f"[bold yellow]目录中没有 PDF 文件：{paper_dir}[/bold yellow]")
                return

        # 追加模式：过滤已入库的论文
        if append and existing_vectors > 0:
            import json
            metadata_path = Path("data/metadata.json")
            if metadata_path.exists():
                with open(metadata_path, "r", encoding="utf-8") as f:
                    metadata = json.load(f)
                existing_sources = set(item.get("source", "") for item in metadata)
                original_count = len(pdf_files)
                pdf_files = [f for f in pdf_files if str(f) not in existing_sources]
                skipped_count = original_count - len(pdf_files)
                if skipped_count > 0:
                    console.print(f"[dim]跳过已入库的 {skipped_count} 个论文[/dim]")
                if not pdf_files:
                    console.print("[bold yellow]没有新论文需要处理[/bold yellow]")
                    return

        # 应用 limit 参数
        if limit and limit < len(pdf_files):
            original_count = len(pdf_files)
            pdf_files = pdf_files[:limit]
            console.print(f"[dim]限制处理数量：{limit}/{original_count}[/dim]")

        console.print(f"[bold blue]准备处理 {len(pdf_files)} 个 PDF 文件[/bold blue]")

        # 显示构建模式
        if append and existing_vectors > 0:
            console.print(f"[dim]模式: 追加模式（保留现有 {existing_vectors} 个向量）[/dim]")
        elif append:
            console.print(f"[dim]模式: 追加模式（新向量库）[/dim]")
        else:
            console.print(f"[dim]模式: 覆盖模式（清空重建）[/dim]")

        # 阶段 1: 加载 PDF
        pdf_loader = PDFLoader(output_dir=output_dir)
        all_elements = []

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("[bold yellow]正在解析 PDF...", total=len(pdf_files))

            for pdf_file in pdf_files:
                try:
                    elements = pdf_loader.load(str(pdf_file))
                    all_elements.extend(elements)
                    progress.update(task, advance=1)
                    console.print(f"[green]✓[/green] {pdf_file.name}: {len(elements)} 个元素")
                except Exception as e:
                    console.print(f"[red]✗[/red] {pdf_file.name}: {e}")
                    continue

        if not all_elements:
            console.print("[bold red]没有成功解析任何 PDF 文件[/bold red]")
            return

        console.print(f"[green]✓[/green] 共解析 {len(all_elements)} 个元素")

        # 阶段 2: 分块处理
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            # 2.1 提取表格
            task = progress.add_task("[bold yellow]提取表格...", total=None)
            tables, non_table_elements = table_handler.extract_tables(all_elements)
            console.print(f"[green]✓[/green] 提取到 {len(tables)} 个表格")

            # 2.2 章节分块（使用新的 chunk_by_sections 方法）
            task = progress.add_task("[bold yellow]章节分块...", total=None)
            section_chunks = section_chunker.chunk_by_sections(non_table_elements)
            console.print(f"[green]✓[/green] 生成 {len(section_chunks)} 个章节块")

            # 2.3 合并所有块（表格 + 章节块）
            task = progress.add_task("[bold yellow]合并分块...", total=None)
            all_chunks = []
            all_chunks.extend(tables)
            all_chunks.extend(section_chunks)
            console.print(f"[green]✓[/green] 共 {len(all_chunks)} 个块")

        # 阶段 3: 生成 Embedding
        with console.status("[bold yellow]正在生成 Embedding..."):
            texts = [chunk.get("text", "") for chunk in all_chunks]
            embeddings = embedding_service.embed_texts(texts, batch_size=10)
            console.print(f"[green]✓[/green] 生成 {len(embeddings)} 个向量")

        # 阶段 4: 构建索引
        with console.status("[bold yellow]正在构建 FAISS 索引..."):
            faiss_store = FaissStore(dimension=embedding_service.dimension)

            # 追加模式：加载现有索引
            start_id = 0
            before_count = 0
            if append and faiss_store.index_path.exists():
                faiss_store.load()
                start_id = faiss_store.num_vectors
                before_count = faiss_store.num_vectors
                console.print(f"[dim]现有向量数：{before_count}[/dim]")

            # 准备元数据
            metadata_list = []
            for i, chunk in enumerate(all_chunks):
                chunk_meta = chunk.get("metadata", {})
                metadata = {
                    "id": start_id + i,
                    "text": chunk.get("text", ""),
                    "source": chunk_meta.get("source", ""),
                    "page": chunk_meta.get("page_start", chunk_meta.get("page", 0)),
                    "element_type": chunk_meta.get("chunk_type", chunk.get("element_type", "text")),
                }
                metadata_list.append(metadata)

            # 添加向量和元数据
            faiss_store.add_vectors(embeddings, metadata_list)
            console.print(f"[green]✓[/green] 索引构建完成（新增 {len(embeddings)} 个向量）")

        # 阶段 5: 保存
        with console.status("[bold yellow]正在保存索引..."):
            faiss_store.save()
            console.print(f"[green]✓[/green] 索引已保存")

        console.print(f"\n[bold green]构建完成！[/bold green]")

        # 显示详细的向量统计
        after_count = faiss_store.num_vectors
        new_count = after_count - before_count

        if append and before_count > 0:
            console.print(f"  - 模式: 追加模式")
            console.print(f"  - 之前向量: {before_count}")
            console.print(f"  - 新增向量: {new_count}")
            console.print(f"  - 总向量数: {after_count}")
        else:
            console.print(f"  - 模式: 新建模式")
            console.print(f"  - 向量数量: {after_count}")

        console.print(f"  - 索引文件: data/faiss.index")
        console.print(f"  - 元数据文件: data/metadata.json")

    except Exception as e:
        console.print(f"\n[bold red]构建失败：{e}[/bold red]")
        raise


@cli.command()
@click.option(
    "--json-path",
    "-j",
    type=click.Path(exists=True),
    help="JSON 文件路径（单个文件）",
)
@click.option(
    "--json-dir",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    help="JSON 文件目录（批量处理）",
)
@click.option(
    "--append",
    is_flag=True,
    help="追加到现有向量库（而非覆盖）",
)
def build_from_json(json_path: Optional[str], json_dir: Optional[str], append: bool):
    """
    从已存在的 JSON 文件构建向量库

    示例：
        # 单个文件
        python src/cli.py build-from-json --json-path data/json_output/paper.json

        # 批量处理整个目录
        python src/cli.py build-from-json --json-dir data/json_output/
    """
    # 检查参数
    if not json_path and not json_dir:
        raise click.BadParameter("必须指定 --json-path 或 --json-dir 参数")
    if json_path and json_dir:
        raise click.BadParameter("--json-path 和 --json-dir 不能同时使用")

    console.print(f"[bold blue]开始从 JSON 构建向量库...[/bold blue]")

    # 加载配置
    cfg = load_config()

    # 初始化组件
    embedding_cfg = cfg["embedding"]
    chunking_cfg = cfg["chunking"]

    embedding_service = EmbeddingService(
        api_key=embedding_cfg.get("api_key") or None,
        base_url=embedding_cfg.get("base_url") or None,
        model=embedding_cfg["model"],
        dim=embedding_cfg["dim"],
    )

    element_chunker = ElementChunker(
        min_size=chunking_cfg["min_size"],
        max_size=chunking_cfg["max_size"],
        overlap=chunking_cfg["overlap"],
        skip_formulas=chunking_cfg["skip_formulas"],
    )

    try:
        # 收集 JSON 文件
        json_files = []
        if json_path:
            json_files.append(Path(json_path))
        elif json_dir:
            json_dir_path = Path(json_dir)
            json_files = sorted(json_dir_path.glob("*.json"))
            if not json_files:
                console.print(f"[bold yellow]目录中没有 JSON 文件：{json_dir}[/bold yellow]")
                return

        console.print(f"[bold blue]准备处理 {len(json_files)} 个 JSON 文件[/bold blue]")

        # 加载 JSON
        json_loader = JSONLoader()
        all_elements = []

        for json_file in json_files:
            try:
                elements = json_loader.load(str(json_file))
                all_elements.extend(elements)
                console.print(f"[green]✓[/green] {json_file.name}: {len(elements)} 个元素")
            except Exception as e:
                console.print(f"[red]✗[/red] {json_file.name}: {e}")
                continue

        if not all_elements:
            console.print("[bold red]没有成功加载任何 JSON 文件[/bold red]")
            return

        console.print(f"[green]✓[/green] 共加载 {len(all_elements)} 个元素")

        # 分块
        with console.status("[bold yellow]正在分块..."):
            chunks = element_chunker.chunk(all_elements)
            console.print(f"[green]✓[/green] 分块完成，共 {len(chunks)} 个块")

        # 生成 Embedding
        with console.status("[bold yellow]正在生成 Embedding..."):
            texts = [chunk.get("text", "") for chunk in chunks]
            embeddings = embedding_service.embed_texts(texts, batch_size=10)
            console.print(f"[green]✓[/green] 生成 {len(embeddings)} 个向量")

        # 构建索引
        with console.status("[bold yellow]正在构建 FAISS 索引..."):
            faiss_store = FaissStore(dimension=embedding_service.dimension)

            # 追加模式：加载现有索引
            if append and faiss_store.index_path.exists():
                faiss_store.load()
                start_id = faiss_store.num_vectors
                console.print(f"[dim]现有向量数：{start_id}[/dim]")
            else:
                start_id = 0

            metadata_list = []
            for i, chunk in enumerate(chunks):
                metadata = {
                    "id": start_id + i,
                    "text": chunk.get("text", ""),
                    "source": chunk.get("metadata", {}).get("source", ""),
                    "page": chunk.get("metadata", {}).get("page", 0),
                    "element_type": chunk.get("metadata", {}).get("type", "text"),
                }
                metadata_list.append(metadata)

            faiss_store.add_vectors(embeddings, metadata_list)
            faiss_store.save()
            console.print(f"[green]✓[/green] 索引已保存（共 {faiss_store.num_vectors} 个向量）")

        console.print(f"\n[bold green]构建完成！[/bold green]")

    except Exception as e:
        console.print(f"\n[bold red]构建失败：{e}[/bold red]")
        raise


@cli.command()
@click.option(
    "--dir",
    "-d",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    help="要扫描的目录",
)
@click.option(
    "--extension",
    "-e",
    default="pdf",
    type=click.Choice(["pdf", "json"]),
    help="文件扩展名",
)
def list_files(dir: Optional[str], extension: str):
    """
    列出可以处理的文件

    示例：
        # 列出 PDF 文件
        python src/cli.py list-files --dir data/papers --extension pdf

        # 列出 JSON 文件
        python src/cli.py list-files --dir data/json_output --extension json
    """
    if not dir:
        console.print("[bold yellow]请指定要扫描的目录：--dir <directory>[/bold yellow]")
        return

    dir_path = Path(dir)
    pattern = f"*.{extension}"
    files = sorted(dir_path.glob(pattern))

    console.print(f"\n[bold blue]在 {dir} 中找到 {len(files)} 个 {extension.upper()} 文件[/bold blue]\n")

    if files:
        table = Table(show_header=True, header_style="bold blue")
        table.add_column("序号", style="dim", width=6)
        table.add_column("文件名", style="cyan")
        table.add_column("大小", style="magenta")

        for i, file in enumerate(files, 1):
            size = file.stat().st_size
            size_str = f"{size / 1024:.1f} KB" if size < 1024 * 1024 else f"{size / (1024 * 1024):.1f} MB"
            table.add_row(str(i), file.name, size_str)

        console.print(table)
    else:
        console.print(f"[yellow]没有找到 {extension.upper()} 文件[/yellow]")


@cli.command()
def clear():
    """
    清空向量库

    示例：
        python src/cli.py clear
    """
    console.print("[bold yellow]正在清空向量库...[/bold yellow]")

    faiss_store = FaissStore()
    faiss_store.clear()

    console.print("[bold green]向量库已清空[/bold green]")


@cli.command()
def info():
    """
    显示向量库信息

    示例：
        python src/cli.py info
    """
    try:
        faiss_store = FaissStore()
        faiss_store.load()

        console.print(f"\n[bold blue]向量库信息[/bold blue]")
        console.print(f"  向量数量: {faiss_store.num_vectors}")
        console.print(f"  索引文件: {faiss_store.index_path}")
        console.print(f"  元数据文件: {faiss_store.metadata_path}")

    except FileNotFoundError:
        console.print("[bold red]向量库不存在，请先构建[/bold red]")
    except Exception as e:
        console.print(f"[bold red]错误：{e}[/bold red]")


if __name__ == "__main__":
    cli()
