# 从题录找到全文

## 先用公开关键词找候选

用[检索记录](README.md)保留数据库、日期、同义词、检索式和筛选理由。确定题目前可用下面的通用词试跑。命令只向 [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) 发送检索词和查询参数，勿输入内部项目名、未公开资料或个人信息。

```powershell
python research.py find "information retrieval" --limit 5
```

候选 CSV 在本地 outputs/search/，每次最多 20 条，按 DOI 去重，未核实且不自动写入正式题录。可能缺年份或其他字段。排序只供初筛，不能据此断言“尚无人研究”。中文另查知网，工程方向另查 IEEE Xplore，并用参考文献和被引文献补查。

## 全文优先顺序

1. 打开 DOI 出版页，查开放获取全文、机构仓储或作者公开版本。区分预印本、作者稿和正式版本，引用时回查版本、页码以及更正或撤稿情况。
2. 订阅材料从学校图书馆的数据入口进入。北京理工大学读者可从[图书馆首页](https://lib.bit.edu.cn/)选择“IEL数据库”或“中国知网（总平台）”。公开访问这两个入口时均可能出现学校统一身份认证。主页可打开不表示某篇文献一定可下载。
3. 由读者在本人设备完成认证。需要校外通道时按[WebVPN 说明](https://itc.bit.edu.cn/its/zxbl/bdb9284794af4232bcb43c63e8ed99a3.htm)或[SSL VPN 说明](https://itc.bit.edu.cn/its/zxbl/3c3db394c73f476ba77cbec115256428.htm)操作。先用一篇已知论文确认机构标识与全文权限。不要把登录凭据、验证码、Cookie、抓包记录或跳转票据交给助手或写入仓库。
4. 核对学校与数据库许可，按需逐篇获取。不以脚本批量下载订阅内容，不自动上传全文到第三方工具。无权访问时保留题录并标“仅见摘要”，尝试图书馆文献传递或向作者索取。
5. 获准在本机处理的文件可放入 literature/fulltext/，按[文献指南](README.md)用 extract 按页提取。若许可仅限个人阅读，保留个人笔记和合法引用，避免复制全文。提取只在执行该命令的机器进行，将内容另发给在线助手属于另一项操作。

## 两地文献管理

可选用 [Zotero 与浏览器 Connector](https://www.zotero.org/support/adding_items_to_zotero) 在论文详情页保存题录，再人工核对题名、作者、年份、出处、DOI 或稳定链接。在允许使用该服务时两端登录自己的账号，按 [Zotero 同步说明](https://www.zotero.org/support/sync) 分开管理题录和附件。受限材料不上传云端，必要时在另一端重新认证获取。

将核实过的条目导出 BibTeX，检查重复键后合入 references.bib，阅读卡用稳定键链接。未选用 Zotero 也可直接从数据库导出题录。跨设备待办只写题录键、公开 DOI 和阅读范围。
