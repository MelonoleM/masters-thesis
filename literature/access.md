# 从题录找到全文

## 先用公开关键词找候选

用[检索记录](README.md)保留数据库、日期、同义词、检索式和筛选理由。**双击根目录 papers.cmd**，输入公开检索词，即可打开本地结果页。该入口会把检索词发送到下列四个来源，勿输入内部项目名、未公开资料或个人信息。也可以在项目根目录用命令行指定检索范围。

```powershell
python research.py find "information retrieval" --limit 5
python research.py find "information retrieval" --source all --limit 5 --open
```

| --source | 查询范围 | 阅读时注意 |
| --- | --- | --- |
| crossref（默认） | [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) 书目查询 | 题名和出版信息需回查 DOI 页面 |
| openalex | [OpenAlex](https://developers.openalex.org/) 作品检索 | 提供已收录的开放版本入口 |
| semantic | [Semantic Scholar](https://api.semanticscholar.org/api-docs) 论文检索 | 首批结果按被引数取得，再按题名命中词数排序，容易漏掉新文献 |
| arxiv | [arXiv](https://info.arxiv.org/help/api/user-manual.html) 短语检索 | 保留预印本版本号，单独核实发表情况 |
| all | 同时查询以上四库 | 某库限流时保留其他库结果，失败不等于零命中 |

每库保留 1 至 20 条。多库查询使用同一主题词，各库字段与排序不同。中文另查知网，工程方向另查 IEEE Xplore，补查前后向引用。检索不完整时记录缺口，不据此断言“尚无人研究”。不要密集重复请求。

## 筛选和转入 Zotero

每次查询在本地 outputs/search/ 生成同名 HTML、CSV 和 RIS。结果页可筛选题名或作者及开放全文线索，不自动下载附件。筛选只影响显示。CSV 可记录决定和理由。RIS 包含全部候选的基本题录，在 [Zotero 的文件导入](https://www.zotero.org/support/kb/importing_standardized_formats) 中选择它，建议放入独立的待筛选分类。保存前核验作者顺序、年份、期刊、卷期、页码和版本。不会改写正式题录库。

学校数据库若支持 RIS 或 EndNote 标记文本导出，选择 UTF-8 后保留原始文件。知网若无 RIS，可试 EndNote 导出，确认文件中有以 %0、%T、%A 开头的行。支持单份转换或多份合并。

```powershell
python research.py merge-ris "private/中文.enw" "private/英文.ris"
```

合并不联网。只保留常用单行基本字段，可能丢失摘要、批注、附件、卷期等。不支持 EndNote 二进制库。相同 DOI 取首次出现的字段并补缺，缺少 DOI 的记录与 arXiv 预印本单独保留。结果文件仅供本地初筛，勿分享带有机构临时访问地址的导出文件。

## 验证学校入口时可用的两条题录

仅供测试，不代表选题。登录后在对应库内查以下题名或 DOI。如果平台显示开放获取，请另选订阅论文验证权限。

- IEEE 的 [A Survey on Knowledge Graphs](https://ieeexplore.ieee.org/document/9416312/)（2022），DOI 为 `10.1109/TNNLS.2021.3070843`。
- 知网的[《知识图谱研究综述》](https://cxjl.cbpt.cnki.net/portal/journal/portal/client/paper/f0e0b62e25ef5caa6359ffe80f26744c)（郭琳等，2023），DOI 为 `10.16009/j.cnki.cn13-1295/tq.2023.06.006`。若公开索引未命中，以期刊元数据和数据库内检索为准。

## 全文优先顺序

2026-12-18 在 Codex 内嵌浏览器复测。知网样本下载成功，已解析 4 页并核对首页题名。IEEE 通过智能网关恢复北理工标识后能按 DOI 检索，但单篇导出超时，再次打开阅读页时返回错误码 418。检索结果页的多篇下载功能也未能保存该样本。需要 IEEE 全文时优先使用 Chrome，按篇核实授权。只看到下载按钮不能标记为已获取全文。

2026-12-17 在本机 Chrome 中从[学校 WebVPN](https://webvpn.bit.edu.cn/)进入以下两个入口。两篇样本均成功保存为 PDF，未遇到付费提示。换设备后需独立认证。

- 知网：选择“中国知网（总平台）” → [图书馆详情页](https://lib.bit.edu.cn/db/detail?id=92) → 智能网关。确认“北京理工大学图书馆”，将检索字段由“主题”切换为“DOI”，粘贴上方中文样本 DOI。详情页选择“PDF下载”。“引用” → EndNote 可查看带 %0、%A、%T 的题录。此次已核对作者和篇名。
- IEEE：选择“IEL” → 智能网关。确认 BEIJING INSTITUTE OF TECHNOLOGY，搜索英文样本 DOI，打开单篇 PDF。本次命中一条，阅读器显示 21 页。
- 本次未见拼图。若无结果，先检查字段和检索词。仅在页面实际弹出验证时请本人处理。

1. 打开 DOI 出版页，查开放获取全文、机构仓储或作者公开版本。区分预印本、作者稿和正式版本，引用时回查版本、页码以及更正或撤稿情况。
2. 订阅材料从学校图书馆的数据入口进入。北京理工大学读者可从[图书馆首页](https://lib.bit.edu.cn/)选择“IEL数据库”或“中国知网（总平台）”。公开访问这两个入口时均可能出现学校统一身份认证。主页可打开不表示某篇文献一定可下载。
3. 由读者在本人设备通过[学校 WebVPN](https://webvpn.bit.edu.cn/) 认证，参阅[校方说明](https://itc.bit.edu.cn/its/zxbl/bdb9284794af4232bcb43c63e8ed99a3.htm)。在同一浏览器内从学校提供的资源入口访问数据库。每库各选一篇未标开放获取的订阅文章，分别核对机构标识、题录、全文是否可读和是否要求付费。开放论文不能验证订阅权限。出现收费或权限不足时停止。不要把登录凭据、验证码、Cookie、抓包记录或跳转票据交给助手或写入仓库。
4. 核对学校与数据库许可，按需逐篇获取。不以脚本批量下载订阅内容，不自动上传全文到第三方工具。无权访问时保留题录并标“仅见摘要”，尝试图书馆文献传递或向作者索取。
5. 获准在本机处理的文件可放入 literature/fulltext/，按[文献指南](README.md)用 extract 按页提取。若许可仅限个人阅读，保留个人笔记和合法引用，避免复制全文。提取只在执行该命令的机器进行，将内容另发给在线助手属于另一项操作。

## 两地文献管理

可选用 [Zotero 与浏览器 Connector](https://www.zotero.org/support/adding_items_to_zotero) 在论文详情页保存题录，再人工核对题名、作者、年份、出处、DOI 或稳定链接。在允许使用该服务时两端登录自己的账号，按 [Zotero 同步说明](https://www.zotero.org/support/sync) 分开管理题录和附件。受限材料不上传云端，必要时在另一端重新认证获取。

将核实过的条目导出 BibTeX，检查重复键后合入 references.bib，阅读卡用稳定键链接。未选用 Zotero 也可直接从数据库导出题录。跨设备待办只写题录键、公开 DOI 和阅读范围。
