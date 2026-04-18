# 知识向量库 LLM 问答助手

基于 FAISS 向量库和 GLM-4.5-air 的科研论文问答系统，支持混合检索（BM25 + 向量）和通用问答。

## 项目概述

构建一个能够处理科研 PDF 论文的知识问答助手，支持：
- 基于向量库的 RAG 问答
- 通用 LLM 问答
- PDF 解析与智能分块

## 技术栈

### 核心组件
- **向量数据库**: FAISS
- **检索方式**: 混合检索（BM25 + 向量）
- **Embedding 模型**: embedding-3
- **LLM 模型**: GLM-4.5-air

### 文档处理
- **数据加载**: OpenDataLoader 原生 JSON
- **分块策略**:
  - `chunk_by_element`: 按元素级分块（表格单独处理）
  - `chunk_by_section`: 按章节分块
  - `chunk_with_min_size`: 最小尺寸控制

## 环境依赖

### 必需环境
- **Python 3.10+**
- **Java 11+** (必须配置在系统 PATH 中，OpenDataLoader 核心依赖)
- **jieba** 分词器，建议准备科研领域自定义词典（用于 BM25 专有名词切分）

### 安装 Java
```bash
# Ubuntu/Debian
sudo apt install openjdk-11-jdk

# CentOS/RHEL
sudo yum install java-11-openjdk

# macOS
brew install openjdk@11

# 验证安装
java -version
```

## 项目结构

```
.
├── src/
│   ├── core/
│   │   ├── faiss_store.py      # FAISS 向量库管理（含元数据并行存储）
│   │   ├── hybrid_retriever.py # BM25 + 向量混合检索
│   │   └── embeddings.py       # Embedding-3 封装
│   ├── loaders/
│   │   ├── pdf_loader.py       # PDF 解析
│   │   └── json_loader.py      # OpenDataLoader JSON 处理
│   ├── chunking/
│   │   ├── element_chunker.py  # 元素级分块（公式过滤）
│   │   ├── section_chunker.py  # 章节分块
│   │   └── table_handler.py    # 表格单独处理
│   ├── llm/
│   │   └── glm_client.py       # GLM-4.5-air 客户端
│   ├── cli.py                  # 统一命令行入口（建库流程）
│   └── qa_system.py            # 主问答系统
├── data/
│   ├── papers/                 # PDF 论文存储
│   ├── dict/
│   │   └── science_dict.txt    # BM25 科研领域自定义词典
│   └── metadata.json           # FAISS 元数据并行存储
├── tests/
│   └── test_*.py
├── .env                        # 环境变量配置
├── .env.example                # 环境变量模板
└── requirements.txt            # 依赖列表
```

## 开发指南

### 分块规则（流水线式处理）

**阶段 1: 元素级切分**
- 使用 `chunk_by_element` 切出初始块（**无重叠**）
- 表格单独分块，保持结构完整性
- **公式直接过滤/跳过**（OpenDataLoader 提取的公式常为乱码 LaTeX，会污染召回结果）

**阶段 2: 小块合并**
- 对长度 < `min_size` 的相邻同类型元素，用 `chunk_with_min_size` 合并

**阶段 3: 兜底截断**
- 仅当合并后或遇到极长段落（超过 `max_size`）时，才使用 `overlap` 进行截断
- overlap 不是全局默认行为，而是截断时的保底策略

**章节边界优先**
- `chunk_by_section` 在上述流程前执行，优先保持章节完整性

### 检索策略
1. BM25 关键词检索（top-k=10，支持自定义词典）
2. 向量语义检索（top-k=10）
3. RRF（Reciprocal Rank Fusion）合并结果

### FAISS 元数据管理
FAISS 是纯向量库，仅存储 ID 和向量，不含文档内容。本项目采用**并行存储**设计：
- FAISS 索引：`faiss.index`（向量 + ID）
- 元数据存储：`data/metadata.json`（文本、来源、页码、元素类型）

检索流程：
1. FAISS 返回向量 ID → 2. 查 metadata.json 获取内容 → 3. 组装上下文送入 LLM

### 代码规范
- 使用 Python 3.10+
- 遵循 PEP 8
- 类型注解（typing）
- Docstring 风格：Google

## 测试

```bash
# PDF 解析测试
pytest tests/test_pdf_loader.py

# 分块测试
pytest tests/test_chunking.py

# 检索测试
pytest tests/test_retriever.py

# 端到端测试
pytest tests/test_e2e.py
```

## 配置说明

所有配置通过 `.env` 文件管理（复制 `.env.example` 为 `.env`）：

```bash
# Embedding 配置
EMBEDDING_MODEL=embedding-3
EMBEDDING_DIM=1024
EMBEDDING_API_KEY=your_api_key_here
EMBEDDING_BASE_URL=https://open.bigmodel.cn/api/paas/v4/

# LLM 配置
LLM_MODEL=glm-4.5-air
LLM_TEMPERATURE=0.3
LLM_MAX_TOKENS=2000
LLM_API_KEY=your_api_key_here
LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4/

# 检索配置
RETRIEVAL_BM25_K=10
RETRIEVAL_VECTOR_K=10
RETRIEVAL_RRF_K=60

# 分块配置
CHUNKING_MIN_SIZE=500
CHUNKING_MAX_SIZE=1000
CHUNKING_OVERLAP=100
CHUNKING_SKIP_FORMULAS=true
```

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入 API Key

# 3. 准备科研词典（可选，提升 BM25 效果）
echo -e "深度学习\n神经网络\n注意力机制" > data/dict/science_dict.txt

# 4. 建库（解析 PDF + 分块 + 向量化）
python src/cli.py build --paper data/papers/paper.pdf

# 5. 启动问答
python src/qa_system.py
```
