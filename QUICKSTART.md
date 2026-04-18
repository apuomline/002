# 快速开始指南

## 一键安装

```bash
# 运行安装脚本
bash install.sh
```

## 手动安装（如果一键安装失败）

### 1. 创建虚拟环境

```bash
cd /home/apu/project/AgentCodes/002
python3 -m venv .venv
source .venv/bin/activate
```

### 2. 升级 pip

```bash
pip install --upgrade pip
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

**如果某个包安装失败，尝试单独安装：**

```bash
# OpenDataLoader（需要 Java 11+）
pip install opendataloader-pdf

# 其他依赖
pip install faiss-cpu rank-bm25 jieba numpy
pip install zhipuai PyPDF2 pdfplumber
pip install click rich python-dotenv
pip install pandas pydantic tqdm
```

## 运行项目

### 激活虚拟环境

```bash
source .venv/bin/activate
```

### 验证安装

```bash
python test_setup.py
```

### 准备 PDF 论文

```bash
# 创建论文目录
mkdir -p data/papers

# 将 PDF 文件复制到 data/papers/ 目录
```

### 构建向量库

```bash
# 单个文件
python src/cli.py build --paper data/papers/your_paper.pdf

# 批量处理
python src/cli.py build --paper-dir data/papers/
```

### 启动问答

```bash
python src/qa_system.py
```

## 常见问题

### Q: 提示 "No module named 'xxx'"

A: 激活虚拟环境后安装缺失的包
```bash
source .venv/bin/activate
pip install xxx
```

### Q: Java 版本不兼容

A: 需要 Java 11+，检查版本
```bash
java -version
```

### Q: OpenDataLoader 安装失败

A: 确保 Java 已安装并在 PATH 中
```bash
which java
java -version
```

### Q: 内存不足

A: 减小批处理大小，在 .env 中设置：
```bash
EMBEDDING_DIM=512  # 使用较小的维度
```

## 项目结构

```
.
├── install.sh           # 一键安装脚本
├── test_setup.py        # 环境测试脚本
├── .env                 # 环境变量配置
├── requirements.txt     # 依赖列表
├── src/                 # 源代码
├── data/                # 数据目录
│   ├── papers/          # PDF 论文存放处
│   └── dict/            # 自定义词典
└── tests/               # 测试文件
```

## 技术支持

如遇问题，请检查：
1. Java 版本是否 >= 11
2. Python 版本是否 >= 3.9
3. 虚拟环境是否已激活
4. .env 文件是否正确配置
