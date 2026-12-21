# 最近一次交接

2026-12-20 至 21 日凌晨 · main · 选题准备，尚未定题

## 公司端从这里接手

首次拉取新版后，学生已授权同一个人 OneDrive 账号同步 7 对 PDF。确认个人客户端的 MastersThesis-PDF 目录已到位后，由公司端 Astra 按 [SYNC](SYNC.md) 执行 `python work.py attachments --folder onedrive`、`python work.py receive` 和 `python work.py attachments`。核对 14 份文件，缺件先查同步进度，避免重复翻译。家中已配置且本机目录指纹一致。

先运行 `python work.py start` 并核对分支，再读 [STATUS](STATUS.md)、[决策](DECISIONS.md) 和[精读队列](literature/catalog/reading-list.md)。学生已读 P001–P003。P004 专项审读，P005–P008 已重点核读，学生是否读完尚未确认。保持数据集优先，再定研究方法。未收到赶工要求。

1. 先按[数据清单](data/catalog.csv)核本机 ESConv 文件版本、指纹和可用划分。[P005](literature/notes/P005.md) 表 2 和附录 C 为 1,053 段、6∶2∶2，[P007](literature/notes/P007.md) 为 1,300 段、8∶1∶1。对照 [P006](literature/notes/P006.md) 的 Dv1、Dv2，明确发言、完整轮次及相邻同策略合并的区别。
2. 核 [P008](literature/notes/P008.md) 的 CPsDD 推理输入。区分生成语料用的路径与预测时可见历史。先写[数据集对照](literature/synthesis/datasets.md)，暂不跑新实验、不碰留出集。案例相关性仍缺独立判断。
3. 继续 [Q009](literature/searches/Q009.md) 的 WOS、ACM 导出和徐振强学位论文缺口。后续读 ENPMR-Bench、Co-RAG、PsyFusion-RAG 等，保留不同版本和失败记录。

## 本轮成果

- [Q005](literature/searches/Q005.md) 至 [Q010](literature/searches/Q010.md) 扩检。按 [L012](journal/L012.md) 的快照，863 条定位记录归为 740 个暂定组，652 组待筛。[总表](literature/catalog/master.csv) 的本机核验列记录家中电脑情况。新增 P005–P008 后共 8 张卡；[综述分类](literature/synthesis/taxonomy.md)已建立。
- [L006](journal/L006.md) 至 [L010](journal/L010.md) 记录数据结构、窗口、并列与方向检查。[S002](studies/S002.md)、[S003](studies/S003.md) 为开发集探索。保留符号减少双负案例位，但 Macro-F1 差值区间跨零。按 [L011](journal/L011.md) 暂停追加实验。新增数据集工位、轨迹分析及归档工具和测试。
- 导师要求准备开题报告和文献综述。[书写说明及两份空白模板](writing/templates/书写说明.md)已整理。正式写作前核实适用学院版本与培养类别。
- 精读默认附中文保版译本，参照 P001，见[长期约定](literature/README.md)。家中有 P001–P003、P005–P008 七份译本，后四份共 59 页，已重排并渲染，正文未逐句校订。原件、译稿、个人样例、数据及运行缓存不随 Git 同步。公司端按 Q 附件清单核对并按[获取说明](literature/access.md)恢复获准原件，不能把本地缺件误记为未做。不要传递认证信息。
