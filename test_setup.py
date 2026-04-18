#!/usr/bin/env python3
"""测试环境配置和依赖安装"""

import sys
import subprocess


def check_python_version():
    """检查 Python 版本"""
    version = sys.version_info
    print(f"Python 版本: {version.major}.{version.minor}.{version.micro}")
    if version.major == 3 and version.minor >= 9:
        if version.minor >= 10:
            print("✓ Python 版本符合要求 (>=3.10)")
        else:
            print("⚠ Python 3.9，建议使用 3.10+，但可以运行")
        return True
    else:
        print("✗ Python 版本不符合要求，需要 3.9+")
        return False


def check_java():
    """检查 Java 环境"""
    try:
        result = subprocess.run(
            ["java", "-version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            print(f"✓ Java 已安装: {version_line}")
            return True
        else:
            print("✗ Java 未安装或不在 PATH 中")
            return False
    except FileNotFoundError:
        print("✗ Java 未找到，请安装 JDK 11+")
        return False


def check_import(module_name, import_name=None):
    """检查模块是否可以导入"""
    if import_name is None:
        import_name = module_name

    try:
        __import__(import_name)
        print(f"✓ {module_name} 已安装")
        return True
    except ImportError:
        print(f"✗ {module_name} 未安装")
        return False


def check_env_file():
    """检查 .env 文件"""
    from pathlib import Path
    env_path = Path(".env")
    if env_path.exists():
        print("✓ .env 文件存在")
        return True
    else:
        print("✗ .env 文件不存在，请复制 .env.example 并配置")
        return False


def main():
    """运行所有检查"""
    print("=" * 50)
    print("环境配置检查")
    print("=" * 50)

    checks = [
        ("Python 版本", check_python_version),
        ("Java 环境", check_java),
        ("dotenv", lambda: check_import("python-dotenv", "dotenv")),
        ("click", lambda: check_import("click")),
        ("rich", lambda: check_import("rich")),
        ("numpy", lambda: check_import("numpy")),
        ("faiss", lambda: check_import("faiss", "faiss")),
        ("jieba", lambda: check_import("jieba")),
        ("rank_bm25", lambda: check_import("rank-bm25", "rank_bm25")),
        ("zhipuai", lambda: check_import("zhipuai")),
        ("PyPDF2", lambda: check_import("PyPDF2")),
        ("pdfplumber", lambda: check_import("pdfplumber")),
        ("opendataloader-pdf", lambda: check_import("opendataloader-pdf", "opendataloader_pdf")),
        (".env 文件", check_env_file),
    ]

    results = []
    for name, check_func in checks:
        print(f"\n检查 {name}...")
        result = check_func()
        results.append((name, result))

    print("\n" + "=" * 50)
    print("检查结果汇总")
    print("=" * 50)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        print(f"{status}: {name}")

    print(f"\n通过率: {passed}/{total} ({passed/total*100:.1f}%)")

    if passed == total:
        print("\n所有检查通过！可以开始使用项目。")
        return 0
    else:
        print("\n部分检查失败，请按照提示进行修复。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
