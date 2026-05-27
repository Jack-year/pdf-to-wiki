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

### 坑 11：Figure X.Y 缺图 — 跨节图片归属错误
- **现象**：Ch4 §4.1 正文引用 Figure 4.1，但图在 Ch04_intro 中。章节拆分后 4.1 节 0 图片。
- **根因**：MinerU 将 `![](images/xxx)` 放在章介绍段，split_book.py 按文本范围归属图片，导致图片属错了节
- **解决**：拆分后必须运行图片一致性检查——逐节确认每个 "Figure X.Y" 引用旁边有 `![]()` 图片

### 坑 12：`![](filename)` 缺少 `images/` 路径前缀
- **现象**：自动修复脚本写成了 `![](file.jpg)` 而非 `![](images/file.jpg)`，图片无法显示
- **根因**：修复图片引用的脚本必须使用 `images/` 前缀
- **解决**：任何图片引用路径必须是 `images/<hash>.jpg`

### 坑 13：中文版图片不同步
- **现象**：英文版修复了图，中文 `_zh` 目录没有同步
- **根因**：翻译时复制了图片，但修复时只改了英文版
- **解决**：图片修复必须同时在英文和中文目录执行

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

## MinerU API 踩坑（mineru-open-api）

### 坑 14：extract 输出结构与本地 MinerU 不同
- **现象**：本地输出在 `auto/` 子目录，API 输出结构可能不同
- **根因**：API 和本地 CLI 是两套独立的输出逻辑，目录结构未必一致
- **解决**：始终用 `Get-ChildItem -Recurse -Filter '*.md'` 通配定位实际 .md 文件，不假设固定路径

### 坑 15：Token 过期或未配置 → extract 静默失败
- **现象**：`mineru-open-api extract` 无 Token 时报错退出
- **根因**：`extract` 命令需要有效的 API Token
- **解决**：
  1. Step 0 预检时运行 `mineru-open-api status` 检测 Token 状态
  2. 未配置时主动降级为本地 `mineru.exe`
  3. 提示用户运行 `mineru-open-api auth` 完成认证

### 坑 16：API 网络超时
- **现象**：大 PDF 通过 API 转换时因网络超时中断
- **根因**：默认超时 300s，大文件可能不够
- **解决**：大 PDF 使用 `--timeout 600` 或更高；`extract` 大文件考虑 `run_in_background`
