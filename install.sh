#!/bin/bash
# 快速安装脚本

set -e

echo "=================================================="
echo "知识向量库 LLM 问答助手 - 安装脚本"
echo "=================================================="

# 检查 Python 版本
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "检测到 Python 版本: $PYTHON_VERSION"

# 创建虚拟环境
echo ""
echo "步骤 1/4: 创建虚拟环境..."
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    echo "✓ 虚拟环境已创建"
else
    echo "✓ 虚拟环境已存在"
fi

# 激活虚拟环境
echo ""
echo "步骤 2/4: 激活虚拟环境..."
source .venv/bin/activate
echo "✓ 虚拟环境已激活"

# 升级 pip
echo ""
echo "步骤 3/4: 升级 pip..."
pip install --upgrade pip -q
echo "✓ pip 已升级"

# 安装依赖
echo ""
echo "步骤 4/4: 安装依赖包..."
echo "这可能需要几分钟，请耐心等待..."

pip install -r requirements.txt

echo ""
echo "=================================================="
echo "安装完成！"
echo "=================================================="
echo ""
echo "请按以下步骤运行项目："
echo ""
echo "1. 激活虚拟环境:"
echo "   source .venv/bin/activate"
echo ""
echo "2. 准备 PDF 论文并放入 data/papers/ 目录"
echo ""
echo "3. 构建向量库:"
echo "   python src/cli.py build --paper data/papers/your_paper.pdf"
echo ""
echo "4. 启动问答系统:"
echo "   python src/qa_system.py"
echo ""
