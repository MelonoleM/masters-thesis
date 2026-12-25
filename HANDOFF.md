# 最近一次交接

2026-12-25 · main · 工作题目《基于大语言模型的情绪支持对话策略推荐方法研究》，未正式定题。

换机按 [SYNC](SYNC.md) 运行 python work.py start。先读 [STATUS](STATUS.md)、[决定](DECISIONS.md)、[L069](journal/L069.md)。此前记录的预算和研究阶段已更新。

- 优先阅读[开题核验稿](writing/开题报告核验稿.md)和[综述核验稿](writing/文献综述核验稿.md)。两份模板对应的 Word 在原机 writing 下，PDF 预览在 outputs/draft 下，依仓库约定只同步 Markdown 正文和空白模板。待学生审阅和核实学院格式、进度、题录要求，导师尚未确认。
- [Q018](literature/searches/Q018.md) 逐条复核 51 篇引文，[Q019](literature/searches/Q019.md) 补查两篇相近方法。只核对关键论据，没有逐篇复现。案例选择已有相关工作，贡献仍需验证。
- [S040](studies/S040.md) 已完成 130 段开发对话的有序候选对照。[S041](studies/S041.md) 中相似案例和历史长度频率均命中 77/130，少数类分别为 17/33 和 1/33。无例与检索仅在 5 道少数类题上命中不同。尚无稳定的检索优势。S034–S039 为统计模型实验，须与大模型排序分开。
- 下次先登记训练集按对话分组的分歧、上限、最小收益及停止条件。正式测试继续封存。不引入专家评分或大模型裁判。原始数据、密钥和 API 账本不入库，切勿按空账本重跑。原机结算 26,716 次，无待结算。前 3,775 次学生确认 3.62 元，随后 22,941 次按高峰未命中估算 34.183956 元，非实际账单。学生已取消累计限额。调用前核对模型和计价日期。

## 12 月 23 日历史交接

2026-12-23 · main · 选题准备，暂停在 DeepSeek 基线复核，尚未定题

## 换机接续

按 [SYNC](SYNC.md) 运行 python work.py start，核对分支后先读 [STATUS](STATUS.md)、[决策](DECISIONS.md)、[S015](studies/S015.md) 与 [L040](journal/L040.md)。此处为历史记录。

- 以英文 ESConv 为主、CPsDD 为辅，拟研究案例检索与重排序，用下一条支持策略预测验证。已有标注自动计分，不安排新增人工评价，暂缓大模型评分。详见 [数据集核查](literature/synthesis/datasets.md)、[模型规模调研](literature/searches/Q013.md)。
- [S014](studies/S014.md) 未替换英文原句，每窗最多四句，100 个开发窗口来自 69 段对话。零样本、固定五例、BM25 五例准确率为 18%、19%、19%。检索增益未得到确认。
- S015 对相同窗口复测，Flash 数字 19%，Pro 数字 12%，Pro 名称 22%。最后一项为事后探索。预测原标注不能直接衡量支持质量。不将结果解释为大模型能力上限。
- 下次先离线冻结两种提示、定义独立开发对话与重复运行方案，避免与本次 69 段重叠。未使用测试集。不得把目标回复混入预测。新增语料外发范围另核，先前审批未允许额外发送真实目标回复。
- 本机账本已结算 1339 次请求，按高峰估算累计 1.633514 元，上限 50 元。账本、脱敏配置、数据、论文全文及密钥均不随 Git 同步。换机不得按新账本从零计费。付费前核对原机账本、费率日期和可用预算。当前无运行中任务。

## 12 月 20 至 21 日历史交接

首次拉取新版后，学生已授权同一个人 OneDrive 账号同步 7 对 PDF。确认个人客户端的 MastersThesis-PDF 目录已到位后，由公司端 Astra 按 [SYNC](SYNC.md) 执行 `python work.py attachments --folder onedrive`、`python work.py receive` 和 `python work.py attachments`。核对 14 份文件，缺件先查同步进度，避免重复翻译。家中已配置且本机目录指纹一致。

先运行 `python work.py start` 并核对分支，再读 [STATUS](STATUS.md)、[决策](DECISIONS.md) 和[精读队列](literature/catalog/reading-list.md)。学生已读 P001–P003。P004 专项审读，P005–P008 已重点核读，学生是否读完尚未确认。保持数据集优先，再定研究方法。未收到赶工要求。

1. 先按[数据清单](data/catalog.csv)核本机 ESConv 文件版本、指纹和可用划分。[P005](literature/notes/P005.md) 表 2 和附录 C 为 1,053 段、6∶2∶2，[P007](literature/notes/P007.md) 为 1,300 段、8∶1∶1。对照 [P006](literature/notes/P006.md) 的 Dv1、Dv2，明确发言、完整轮次及相邻同策略合并的区别。
2. 核 [P008](literature/notes/P008.md) 的 CPsDD 推理输入。区分生成语料用的路径与预测时可见历史。先写[数据集对照](literature/synthesis/datasets.md)，暂不跑新实验、不碰留出集。案例相关性仍缺独立判断。
3. 继续 [Q009](literature/searches/Q009.md) 的 WOS、ACM 导出和徐振强学位论文缺口。后续读 ENPMR-Bench、Co-RAG、PsyFusion-RAG 等，保留不同版本和失败记录。

### 前次成果

- [Q005](literature/searches/Q005.md) 至 [Q010](literature/searches/Q010.md) 扩检。按 [L012](journal/L012.md) 的快照，863 条定位记录归为 740 个暂定组，652 组待筛。[总表](literature/catalog/master.csv) 的本机核验列记录家中电脑情况。新增 P005–P008 后共 8 张卡；[综述分类](literature/synthesis/taxonomy.md)已建立。
- [L006](journal/L006.md) 至 [L010](journal/L010.md) 记录数据结构、窗口、并列与方向检查。[S002](studies/S002.md)、[S003](studies/S003.md) 为开发集探索。保留符号减少双负案例位，但 Macro-F1 差值区间跨零。按 [L011](journal/L011.md) 暂停追加实验。新增数据集工位、轨迹分析及归档工具和测试。
- 导师要求准备开题报告和文献综述。[书写说明及两份空白模板](writing/templates/书写说明.md)已整理。正式写作前核实适用学院版本与培养类别。
- 精读默认附中文保版译本，参照 P001，见[长期约定](literature/README.md)。家中有 P001–P003、P005–P008 七份译本，后四份共 59 页，已重排并渲染，正文未逐句校订。原件、译稿、个人样例、数据及运行缓存不随 Git 同步。公司端按 Q 附件清单核对并按[获取说明](literature/access.md)恢复获准原件，不能把本地缺件误记为未做。不要传递认证信息。
