# PDF 解析失败原因分析

## 问题概述

三个 PDF 文件解析失败：
- ❌ MEW-UNet.pdf (922 KB)
- ❌ MedNeXt.pdf (809 KB)
- ❌ TransAttUnet.pdf (1.5 MB)

## 错误原因分析

### 1. StackOverflowError (MEW-UNet.pdf, MedNeXt.pdf)

**错误堆栈关键点**：
```
at org.opendataloader.pdf.utils.BulletedParagraphUtils.isLabeledLine()
at org.opendataloader.pdf.processors.LevelProcessor.setLevelForTable()
```

**根本原因**：
- **深度嵌套结构**：这些 PDF 包含高度嵌套的表格或列表
- **递归过深**：OpenDataLoader 使用递归算法处理层级结构
- **默认栈空间不足**：Java 默认栈空间 (~512KB) 无法处理深度递归

**具体特征**：
1. **复杂表格**：多层嵌套表格（表格内嵌套表格）
2. **多级列表**：深度嵌套的项目符号列表
3. **特殊格式**：包含大量特殊字符或格式的文档

### 2. 解析错误 (TransAttUnet.pdf)

**可能原因**：
1. **损坏的 PDF 结构**：内部结构不符合 PDF 规范
2. **特殊编码**：使用了非标准的字体编码
3. **加密内容**：包含加密的部分
4. **复杂图形**：大量复杂图形或图像

## 解决方案

### 方案 1：增加 Java 栈空间（推荐）

```bash
# 设置 Java 栈空间为 4MB
export JAVA_OPTS="-Xss4m"

# 然后运行构建
python src/cli.py build --paper data/papers/MEW-UNet.pdf
```

### 方案 2：使用环境变量

```bash
# 在 .env 文件中添加
JAVA_OPTS="-Xmx4g -Xss4m"

# 或在命令行中设置
JAVA_OPTS="-Xss4m" python src/cli.py build --paper data/papers/MEW-UNet.pdf
```

### 方案 3：单独处理问题文件

```bash
# 逐个处理，避免批量处理时的内存积累
source venv/bin/activate
export JAVA_OPTS="-Xss4m"

python src/cli.py build --paper data/papers/MEW-UNet.pdf --append
python src/cli.py build --paper data/papers/MedNeXt.pdf --append
python src/cli.py build --paper data/papers/TransAttUnet.pdf --append
```

### 方案 4：使用替代 PDF 解析器

如果 OpenDataLoader 仍然无法处理，可以考虑：

1. **PyPDF2**：更简单但功能较弱
2. **pdfplumber**：专注于表格提取
3. **PyMuPDF (fitz)**：速度快，支持复杂格式
4. **unstructured**：基于多种解析器的统一接口

## 实施建议

### 短期解决方案

1. **增加 Java 栈空间**：
   ```bash
   export JAVA_OPTS="-Xss4m"
   ```

2. **重试解析**：
   ```bash
   # 单独重试失败的文件
   python src/cli.py build --paper data/papers/MEW-UNet.pdf
   ```

### 长期解决方案

1. **添加备用解析器**：实现 fallback 机制，当 OpenDataLoader 失败时使用其他解析器
2. **预处理 PDF**：使用工具修复 PDF 结构问题
3. **错误处理优化**：更优雅地处理解析失败的情况

## 测试验证

### 测试命令

```bash
# 激活环境
source venv/bin/activate

# 增加栈空间
export JAVA_OPTS="-Xss4m"

# 测试单个文件
python src/cli.py build --paper data/papers/MEW-UNet.pdf
```

### 预期结果

如果栈空间问题，设置 `-Xss4m` 后应该可以正常解析。

## 总结

**主要问题**：Java 栈空间不足导致递归深度过大

**推荐解决方案**：设置 `JAVA_OPTS="-Xss4m"`

**影响范围**：仅影响特定复杂结构的 PDF，不影响其他文件
