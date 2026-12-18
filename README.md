# masters-thesis

硕士课题共享工作区。当前计划见 [STATUS.md](STATUS.md)，环境取舍见[设计方案](DESIGN.md)。

## 跨设备工作

新电脑克隆后运行 `python work.py setup`。日常开始用 `python work.py start`，收工前更新[交接](HANDOFF.md)并运行 `python work.py finish`。检查通过后复核文件并提交推送。详见[两地同步](SYNC.md)、[决策记录](DECISIONS.md)和[里程碑](ROADMAP.md)。

查论文从[检索与全文获取](literature/access.md)开始。Windows 双击 **papers.cmd**，输入允许公开的关键词，即可查询四个来源并打开本地候选页。仅查 Crossref 可用 `python research.py find "关键词"`。

## 第一次打开

Windows 下双击根目录的 **open.cmd**。它会重建并打开离线首页，可搜索标题与正文，点开条目直接阅读。也可以在编辑器里从本页进入。首页是只读快照，修改对应的 Markdown 后重新打开。首页包含笔记正文，请勿直接对外分享。

**第一次讨论**从[选题访谈单](topics/intake.md)开始。把感兴趣的现象写下来，列出能取得的材料和必须确认的限制，再建候选题卡。用[对照表](topics/compare.md)决定先试哪一个。

## 新建记录

在项目根目录打开 PowerShell。引号里的文字换成实际标题，每行单独使用。每条命令会显示新文件路径，并刷新首页。

```powershell
.\.venv\Scripts\python.exe research.py new topic "想研究的具体问题"
.\.venv\Scripts\python.exe research.py new search "数据库与检索主题"
.\.venv\Scripts\python.exe research.py new paper "论文原题"
.\.venv\Scripts\python.exe research.py new study "准备怎样验证"
.\.venv\Scripts\python.exe research.py new meeting "本次需要导师决定什么"
.\.venv\Scripts\python.exe research.py new log "这次尝试改变了什么"
```

已有题录时，在建阅读卡的命令末尾加 `--key 实际题录键`。未填键的卡片会提示待核实。标题可以修改，保留文件编号便于链接。多人同时工作请避免分配同一编号。

| 要做的事 | 从哪里开始 | 产出 |
| --- | --- | --- |
| 比较方向 | [选题对照](topics/compare.md) | topics/T001.md 起 |
| 找论文与核对出处 | [文献指南](literature/README.md) | literature/searches/Q001.md、notes/P001.md 与 [BibTeX](literature/references.bib) |
| 设计与执行 | [研究记录](studies/README.md)、[分析代码](src/README.md) | studies/S001.md 与本地 outputs/ |
| 管理原件和数据 | [材料管理与备份](data/README.md) | 材料清单、字段字典 |
| 组会与复盘 | [日志指南](journal/README.md) | journal/M001.md、L001.md |
| 写作 | [论断与证据](writing/claims.md)、[提纲](writing/outline.md) | writing/ 下的章节草稿 |

## 常用工具

```powershell
.\.venv\Scripts\python.exe research.py check
.\.venv\Scripts\python.exe research.py build
.\.venv\Scripts\python.exe research.py demo
.\.venv\Scripts\python.exe research.py hash "data/raw/文件名"
.\.venv\Scripts\python.exe research.py extract "literature/fulltext/文件名.pdf"
```

- `check` 检查约定格式的本地链接、单篇引用、题录键重复与部分敏感路径是否已被 Git 跟踪。不能判断材料授权、事实与学术质量。出错时返回非零。
- `build` 补齐空目录，生成 index.html。首页收录固定指南和自动编号记录，自行添加的任意文件不会自动收录。
- `demo` 仅用合成数据，在独立的 outputs/demo/ 时间目录生成 CSV 与 run.json。可复查输入指纹、脚本版本、参数和结果。
- `hash` 计算单个文件的 SHA-256。`extract` 需要安装可选依赖，按页提取本地 PDF 的文字，不含 OCR。

## 换电脑或恢复环境

本机已创建 .venv。基础命令依赖 Python 3.11 或以上的标准库，在 Python 3.13.2 上验证。推荐使用项目解释器，以获得排版后的阅读视图和 PDF 提取功能。新电脑在根目录执行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe research.py build
.\.venv\Scripts\python.exe research.py check
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

无需激活环境。若系统 Python 没有可选依赖，直接用 `python research.py build` 生成的是纯文本阅读视图。可双击 open.cmd 恢复项目环境下的首页。非 Windows 系统使用 .venv/bin/python，生成后打开 index.html。

## 协作边界

- [协作约定](AGENTS.md)供后续 Codex 会话接续。手工维护的核心是 STATUS.md 和研究记录，生成的 index.html 无需手改。
- private/、全文、原始与派生数据、运行产物、Word、PDF 等默认忽略。数据目录只追踪说明和两份可共享清单。忽略规则对已跟踪文件无效。提交前检查 `git status` 和 `git diff --cached`，确认没有受限内容。
- 本地忽略文件不会随 Git 恢复，尤其是 Word 主稿与最终 PDF。按[备份说明](data/README.md)单独保护。不要将账号、密钥、身份信息或未获准共享的原文放入研究笔记。

## Astra 文献工作站

双击 open.cmd 打开离线首页。对话中可直接使用以下两个工位。

- **文献检索调研工位** 用 $astra-survey 或“调研情绪轨迹检索，列出最接近的对照方法”。从 papers.cmd 检索，保存 Q 记录，候选按原文版本去重。
- **文献精读解析工位** 用 $astra-reading 或“精读 Q004 中 Wu 等的论文，解释表 2”。支持速读、精读、教学、审稿。P 卡保留图表位置、方法与复现条件，关联来源 Q。

[查看检索与阅读指南](literature/README.md)
