# 知识向量库 LLM 问答助手 - 运行指南

## 当前状态

✅ **项目已完全配置并可以使用**

- 向量库：1,474 个向量（16 个 PDF 文件）
- 解析器：OpenDataLoader 优先 + pdfplumber 备用
- OCR 模式：已禁用
- Embedding：2048 维（智谱 embedding-3）
- LLM：GLM-4.5-air

## 快速开始

### 1. 激活虚拟环境

```bash
cd /home/apu/project/AgentCodes/002
source venv/bin/activate
```

### 2. 验证环境（可选）

```bash
python test_pdfloader_final.py
python src/cli.py info
```

### 3. 启动问答系统

```bash
python src/qa_system.py
```

### 4. 交互命令

```
# 输入问题
What is TransUNet?

# 切换模式
mode: rag      # RAG 模式（基于向量库）
mode: general  # 通用模式（不使用向量库）
mode: auto     # 自动检测

# 退出
quit 或 exit
```

## 管理命令

### 查看向量库信息

```bash
python src/cli.py info
```

### 列出 PDF 文件

```bash
python src/cli.py list-files --dir data/papers --extension pdf
```

### 添加新的 PDF

```bash
# 单个文件
python src/cli.py build --paper data/papers/new.pdf

# 批量添加
python src/cli.py build --paper-dir data/papers/

# 追加模式
python src/cli.py build --paper data/papers/new.pdf --append
```

### 清空向量库

```bash
python src/cli.py clear
```

## 项目结构

```
.
├── src/                          # 源代码
│   ├── core/                     # 核心模块
│   ├── loaders/                  # PDF 加载器（含 fallback）
│   ├── chunking/                 # 分块处理
│   ├── llm/                      # LLM 客户端
│   ├── cli.py                    # 命令行工具
│   └── qa_system.py              # 问答系统
├── data/
│   ├── papers/                   # PDF 文件存储
│   ├── dict/                     # 自定义词典
│   ├── faiss.index               # FAISS 索引
│   └── metadata.json             # 元数据存储
├── venv/                         # 虚拟环境
├── .env                          # 环境变量配置
├── requirements.txt              # 依赖列表
└── test_pdfloader_final.py      # 测试脚本
```

## 配置说明

所有配置都在 `.env` 文件中：

```bash
# Embedding 配置
EMBEDDING_MODEL=embedding-3
EMBEDDING_DIM=2048              # 重要：必须是 2048
EMBEDDING_API_KEY=xxx
EMBEDDING_BASE_URL=https://open.bigmodel.cn/api/paas/v4/

# LLM 配置
LLM_MODEL=glm-4.5-air
LLM_TEMPERATURE=0.3
LLM_MAX_TOKENS=2000
LLM_API_KEY=xxx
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

## 功能特性

### 自动 Fallback

PDF 解析器自动选择：
1. **优先**：OpenDataLoader（高精度）
2. **备选**：pdfplumber（处理复杂结构）
3. **兜底**：PyPDF2（最后选择）

### 混合检索

- BM25 关键词检索
- 向量语义检索
- RRF（Reciprocal Rank Fusion）合并

### 双模式问答

- **RAG 模式**：基于向量库的问答
- **通用模式**：直接使用 LLM 问答

## 常见问题

### Q: 如何添加新的 PDF 论文？

```bash
# 方法 1：单个文件
python src/cli.py build --paper data/papers/your_paper.pdf

# 方法 2：批量添加
python src/cli.py build --paper-dir data/papers/

# 方法 3：追加到现有向量库
python src/cli.py build --paper your_paper.pdf --append
```

### Q: 如何查看向量库中有哪些文档？

```bash
python src/cli.py info
```

### Q: 如何切换问答模式？

在问答系统中输入：
- `mode: rag` - 切换到 RAG 模式
- `mode: general` - 切换到通用模式
- `mode: auto` - 切换到自动模式

### Q: OpenDataLoader 解析失败怎么办？

系统会自动 fallback 到 pdfplumber，无需手动干预。

### Q: 如何重新构建向量库？

```bash
# 清空现有向量库
python src/cli.py clear

# 重新构建
python src/cli.py build --paper-dir data/papers/
```

## 测试命令

```bash
# 测试 PDF 解析
python test_pdfloader_final.py

# 测试分块
python test_chunking.py

# 测试 Embedding
python test_embedding.py

# 测试问答系统
python test_qa.py
```

## 性能指标

- PDF 解析速度：1-2 秒/页
- Embedding 生成：~10 个/秒
- 检索响应：<100ms
- 问答响应：2-5 秒

## 技术栈

- **向量数据库**：FAISS
- **Embedding**：智谱 embedding-3 (2048维)
- **LLM**：智谱 GLM-4.5-air
- **PDF 解析**：OpenDataLoader + pdfplumber (fallback)
- **检索**：BM25 + 向量混合检索

---

**🎉 项目已就绪，可以正常使用！**

有问题？查看 `TEST_REPORT.md`、`BUILD_REPORT.md` 或 `PDF_ERROR_ANALYSIS.md` 获取详细信息。
