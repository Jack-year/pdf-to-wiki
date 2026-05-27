---
name: pdf-to-wiki
description: |
  Convert PDF books into structured markdown (工程光学-style chapter/section hierarchy)
  using MinerU (local CLI or cloud API) + automated splitting. Use when user asks to
  convert/import/transform PDFs, 转化PDF, 把PDF加入wiki, 结构化PDF, structure a book,
  or mentions MinerU/magic-pdf/mineru-open-api.
  Handles textbooks (chapter-section), tutorials (flat headings), and single articles.
  Covers full pipeline: MinerU → verify → analyze → split → validate.
  Two conversion backends: extract (precise/cloud API) and local CLI.
---

# PDF to Wiki

将 PDF 通过 MinerU OCR 转为 markdown，然后自动拆分为 `raw/books/<书名>/` 下的分层结构。

## 硬约束

- **输出路径**：必须是 `raw/books/<书名>/`，临时文件 `_mineru_output/` 用完即删
- **禁用 PowerShell 处理中文内容**——拆分/文本处理必须用 Python（PS 5.1 UTF-8 有系统性缺陷）
- 大 PDF（≥100 页）用 `run_in_background: true`，否则阻塞会话
- **API 命令用 PowerShell 执行**（`mineru-open-api` 是原生 exe，不涉及中文管道，安全）

## 流程

### 0. 预检

```
1. PDF 文件名 → 去首尾空格（有空格则复制到 D:\keil5\Temp\<clean>.pdf）
2. 确认 mineru-open-api 可用（npm list -g mineru-open-api）
3. 检测 Token 状态 → 决定转换方式（见下方决策树）
4. 估时并告知用户
```

**转换方式决策树**（LLM 自动判断，选择结果告知用户）：

| 条件 | 选择 | 理由 |
|------|------|------|
| Token 已配置 | `extract`（云端 API） | 高精度，支持图片/表格/公式，速度快 |
| Token 未配置 | 本地 `mineru.exe` | 离线兜底，同样高精度，无文件大小限制 |
| 用户明确指定方式 | 尊重用户选择 | 覆盖自动判断 |

**Token 检测**：

```powershell
mineru-open-api status
```

未配置 Token 时：
- 告知用户："建议运行 `mineru-open-api auth` 配置 Token 以使用云端高精度转换。本次使用本地 mineru.exe。"

**估时**：
| 方式 | 小 PDF（<100页） | 大 PDF（≥100页） |
|------|-----------------|-------------------|
| extract（云端） | 前台 2-5min | 后台 10-30min |
| 本地 mineru.exe | 前台 2-5min | 后台 30+min |

### 1. MinerU 转换

根据 Step 0 决策树选择的转换方式。

#### 1a. extract（云端 API 高精度模式）

```powershell
mineru-open-api extract "<PDF>" -o "<book>/_mineru_output/" -l ch
```

- 需要已配置 Token（Step 0 已验证）
- 输出：`_mineru_output/<pdf_name>/` 目录，内含 `<pdf_name>.md` + `images/`
- 大 PDF（≥100页）用 `run_in_background: true`
- 标记 `CONV_MODE=extract`

#### 1b. 本地 mineru.exe（离线兜底）

```powershell
# 正常（模型已缓存）
& 'C:\Python312_env\Scripts\mineru.exe' -p '<PDF>' -o '<book>/_mineru_output' -b pipeline -l ch

# 首次或 WinError 1314 → 管理员运行
Start-Process 'C:\Python312_env\Scripts\python.exe' `
  -ArgumentList '-m mineru.cli.client -p "<PDF>" -o "<out>" -b pipeline -l ch' `
  -Verb RunAs -Wait
```

- 输出：`_mineru_output/<pdf_name>/auto/<pdf_name>.md` + `images/`
- 标记 `CONV_MODE=local`

**通用定位规则**（两种方式输出结构不同，统一用通配定位）：

```powershell
$md = Get-ChildItem '<book>/_mineru_output' -Recurse -Filter '*.md' | Select-Object -First 1
```

### 2. 质量验证

```powershell
# 统计行数/字符/图片引用/标题列表
$md = Get-ChildItem '<book>/_mineru_output' -Recurse -Filter '*.md' | Select-Object -First 1
$lines = (Get-Content $md -Encoding UTF8).Count
Select-String -Path $md -Pattern '^#+\s' -Encoding UTF8 | Select LineNumber, Line
```

展示给用户：行数 vs 页数、标题数/层级、图片引用 vs 实际 jpg（允许差异，只复制引用的）。

### 3. 结构分析 + 用户确认

判定文档类型：

| 类型 | 特征 | 策略 |
|------|------|------|
| 教科书 | `CHAPTER X` / `第X章` + `X.Y` 节号 | 章→节两层 |
| 教程/手册 | 扁平标题 | 按 `##` + 语义边界拆节 |
| 单篇 | < 5 标题 | 不拆分，直接放 raw/ |

**关键规则**：
- 跳过 TOC 区间（CONTENTS ~ PREFACE/第一章 之间）
- 缺失的章标题（OCR 漏识别）→ 从节号反向推断
- **展示结构给用户确认后再拆分**

### 4. 自动拆分

用 `scripts/split_book.py`（支持中英文章节格式）：

```powershell
python 'C:\Users\刺心\.claude\skills\pdf-to-wiki\scripts\split_book.py' `
  '<full_md路径>' '<images路径>' '<raw/books/书名>' '<书名>' `
  '{"1":"几何光学","2":"近轴光学"}'  # 中文章节名映射（可选）
```

脚本自动处理：LaTeX 清洗 → TOC 跳过 → 章/节拆分 → 图片分配 → 目录生成。

**特殊情况**：当 split_book.py 不适用（文档无标准章节号），改用内联 Python 按语义切分。

### 5. 图片一致性检查（关键验证步骤）

拆分后每个 .md 文件可能出现「提到 Figure X.Y 但没有图」的问题——MinerU 把 `![]()` 放到了章介绍而非具体节中。

用 Python 做全量检查：

```python
# 逐节扫描：检查 "Figure X.Y" 文字引用是否同时有 ![]() 图片
# 如果缺图，从同一章的其他节查找该图片并复制过来
```

**检查脚本核心逻辑**：
1. 对每个节，解析所有 `Figure X.Y` 引用
2. 检查每个引用附近（3行内）是否有 `![](images/...)` 
3. 如果缺图，扫描本章其他节找到该图片 → 复制图片 → 添加引用
4. 同时修复中文版（`_zh` 目录）的同步问题

### 6. 中英文同步

- 所有图片修复必须同时应用到 `_zh` 中文目录
- 验证：中文版每节图片数 = 英文版每节图片数

### 7. 清理

删除 `_mineru_output/`。

## 目标结构

```
raw/books/<书名>/
├── 目录/<书名>目录.md
├── Chapter01_章节名/      或  第一章_几何光学/
│   ├── Ch01_intro.md
│   ├── 1.1_节名/
│   │   ├── 1.1_节名.md
│   │   └── images/
│   └── ...
└── ...
```

英文教材保留英文目录名，中文教材可用中文。

## 踩坑速查（详见 references/pitfalls-and-workflow.md）

| # | 坑 | 解决 |
|----|------|------|
| 1 | 文件名尾部空格 → Windows 路径错误 | 预检时复制到干净路径 |
| 2 | 输出在 `auto/` 子目录 | 始终 Get-ChildItem 通配 |
| 3 | 图片比引用多（layout 产物） | 只复制 md 引用的 |
| 4 | ≥100 页阻塞 | run_in_background |
| 5 | PS 中文乱码 | 拆分用 Python |
| 6 | CHAPTER 标题被 OCR 遗漏 | 从节号推断 |
| 7 | LaTeX 公式污染目录名 | clean_dir_name() |
| 8 | TOC 条目被当正文 | 跳过 CONTENTS~PREFACE |
| 9 | 首次运行 HF 模型/权限 | 管理员跑一次 |
| 10 | 输出到 raw/book 而非 raw/books | 硬约束（见上方） |
| 11 | extract 输出结构异于本地 | 始终 Get-ChildItem -Recurse 定位 |
| 12 | Token 未配置 → extract 不可用 | mineru-open-api status 预检，降级本地 |
| 13 | API 网络超时 | extract --timeout 600（大 PDF 增加超时） |
