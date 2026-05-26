# 踩坑记录 — 完整版

基于 CODEV软件及应用（20页教程）和 Fundamental Optical Design（311页教材/13章/281节）两次实战。

## 环境问题

### 坑 1：Windows 符号链接权限
- **现象**：MinerU 首次运行需从 HuggingFace 下载模型，创建 symlink 时 `WinError 1314`
- **根因**：Windows 默认禁止非管理员创建符号链接
- **解决**：`Start-Process -Verb RunAs -Wait` 以管理员运行一次，模型缓存后无需再提权

### 坑 2：MinerU 输出路径嵌套
- **现象**：以为输出在 `<output>/<pdf_name>/<pdf_name>.md`，实际在 `<output>/<pdf_name>/auto/<pdf_name>.md`
- **解决**：始终用 `Get-ChildItem -Recurse` 通配定位实际 .md 文件

### 坑 3：大 PDF 转换耗时
- **现象**：311 页 = 35 分钟（5 批 × 64 页），前台等待用户体验极差
- **解决**：≥100 页必须 `run_in_background: true`，完成后通知用户

## 数据质量问题

### 坑 4：图片多于引用
- **现象**：870 jpg vs 230 markdown 引用（CODEV 也是 33 vs 24）
- **根因**：MinerU 中间文件（layout.pdf、middle.json）产生额外图片
- **解决**：只复制 markdown 中 `![](images/xxx.jpg)` 实际引用的图片

### 坑 5：MinerU 遗漏部分标题
- **现象**：Fundamental Optical Design 的 Chapter 2 和 Chapter 9 没有 `## CHAPTER X` 标题，直接跳到 `## 2.1 ...`
- **根因**：全大写的 `CHAPTER` 格式 OCR 识别率不完美
- **解决**：从 `## X.1` 节号反向推断缺失的章边界；预设已知章节名映射表

### 坑 6：LaTeX 公式污染目录名
- **现象**：目录名如 `4.4.1.1 Defocus $-\phantom{}_0 w_{20} r^{2}$` 导致 Windows `FileNotFoundError`
- **解决**：`clean_dir_name()` 函数正则去除所有数学标记和非法字符

### 坑 7：TOC 条目与正文混叠
- **现象**：PDF 前的目录页有 `## Chapter 3 Ray Tracing / 45`，正文有 `## CHAPTER 3 RAY TRACING`，两种格式都被解析为章节
- **解决**：定位 TOC 区间（`## CONTENTS` 到 `## PREFACE`），跳过该区间所有标题

## 工具链问题

### 坑 8：PowerShell 5.1 UTF-8 编码灾难 — 最严重
- **现象**：PS 5.1 处理中文文件名和内容时系统性乱码
  - `第1章` 显示为 `绗?{chapNum}绔?`
  - 字符串比较全部失败
  - 使用中文目录名的脚本逻辑全乱
- **教训**：**任何涉及中文路径/内容的批量处理必须用 Python**
- **边界**：简单的 `Get-ChildItem`、`Copy-Item` 等文件操作可用 PowerShell，但不创建/比较/匹配中文内容

### 坑 9：PDF 文件名问题
- **现象**：`Fundamental Optical Design .pdf`（.pdf 前有空格）导致 MinerU 在 Windows 上创建目录失败
- **解决**：步骤 0 预检中检查组名，必要时复制到 `D:\keil5\Temp\<clean>.pdf`

### 坑 10：输出目录错误
- **现象**：两次都输出到 `raw/book/` 而非 CLAUDE.md 规定的 `raw/books/`
- **解决**：在 SKILL.md 中硬约束输出路径

## 两次实战对比

| 维度 | CODEV软件及应用 | Fundamental Optical Design |
|------|----------------|---------------------------|
| 页数 | 20 | 311 |
| 文件大小 | 0.66 MB | 3.23 MB |
| MinerU 耗时 | ~2 分钟 | ~35 分钟 |
| 文档类型 | 扁平教程 | 章节式教材 |
| 拆分方式 | 手动逐文件 Write | Python 自动 281 节 |
| 章数 | 无章（9 个主题节） | 13 章 + 前言/符号表 |
| 主要踩坑 | 首次安装、路径嵌套 | 编码问题、TOC混叠、LaTeX污染 |
