#!/bin/bash
# 检查 Python 版本并创建虚拟环境

echo "正在检查 Python 版本..."
echo ""

# 检查系统中的 Python 版本
echo "系统可用的 Python 版本："
ls -la /usr/bin/python* 2>/dev/null || echo "  /usr/bin/python* 未找到"
echo ""

# 查找 Python 3.10
PYTHON310=$(which python3.10 2>/dev/null)

if [ -n "$PYTHON310" ]; then
    echo "✓ 找到 Python 3.10: $PYTHON310"
    echo ""
    echo "建议使用以下命令创建虚拟环境："
    echo "  cd /home/apu/project/AgentCodes/002"
    echo "  python3.10 -m venv .venv"
    echo "  source .venv/bin/activate"
    echo "  python --version"
else
    echo "✗ 未找到 Python 3.10"
    echo ""
    echo "当前系统 Python 版本："
    python3 --version
    echo ""
    echo "可以使用当前版本创建虚拟环境（3.9+ 即可）："
    echo "  cd /home/apu/project/AgentCodes/002"
    echo "  python3 -m venv .venv"
    echo "  source .venv/bin/activate"
    echo "  python --version"
fi
