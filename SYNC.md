# 两台电脑接续研究

Windows 可在仓库根目录双击 setup.cmd 初始化、begin.cmd 开始研究、finish.cmd 做收工检查。首次克隆、复核和授权推送见下方。

同一时间以一台电脑为主。换机前先确认推送成功。只把单位、学校和资料授权允许共享的内容放入 Git。使用单位设备前确认可使用个人仓库。两端分别登录 Git，禁止复制凭据或整个虚拟环境。

## 首次使用

在第二台电脑准备好 Git 和 Python 3.11 以上版本，推荐与现有环境一致的 3.13.2。已有本地副本时跳过克隆，先检查 `git status`，保护未提交工作。

```powershell
git clone https://github.com/MelonoleM/masters-thesis.git
cd masters-thesis
python work.py setup
```

setup 创建或复用 .venv，安装固定依赖并检查环境、重建首页。`python work.py doctor` 检查 Python 最低版本、Git、依赖版本及兼容性。依赖变更后重跑 setup。脚本不会安装 Git 或系统 Python。

## 开始研究

运行 `python work.py start`。仅在工作区干净、当前分支跟踪 origin 同名分支时获取更新，只做快进。若本地领先会提示。分叉或网络失败时停止，先查看 `git status -sb` 和 `git log --oneline --graph --all -12`，不要强推、清空或自动覆盖。离线只读本地进度可用 `python work.py resume`，不会检查远端。

读[上次交接](HANDOFF.md)、[当前计划](STATUS.md)和[关键决定](DECISIONS.md)，按需要打开关联记录。首页可用 open.cmd 打开，它本身不做 Git 同步。

## 今天收工

1. 把完成的事、证据、未决问题和下一步写回 HANDOFF.md。阶段或任务变化时更新 STATUS.md，重要取舍追加到 DECISIONS.md。
2. 运行 `python work.py finish`。检查环境、链接、引用、疑似密钥、大文件、交接文件是否改动和远端差异。会列出 Git 变更，不会自动暂存、提交或推送。规则无法识别全部敏感内容，也不验证交接语义。
3. 确认共享范围后逐一暂存相关文件，复核差异，提交并推送。下例假设只改了交接和计划。研究中的半成品可用 `wip:` 说明未完成部分。

```powershell
git add -- HANDOFF.md STATUS.md
git diff --cached
python work.py finish
git commit -m "docs: 更新选题进度与交接"
git push
git status -sb
```

逐条执行，任一步失败即停。工作区干净且与远端一致才算已交接。未推送的本地提交在另一端不可见。推送被拒绝时保留两边历史，先核对改动再处理。

## 临时分支与标签

- 日常使用 main。独立实验举例：`git switch -c codex/experiment-baseline`，首次提交后用 `git push -u origin HEAD` 建同名上游。首次推送前若 finish 提示没有上游，先做本地检查及人工复核。切换电脑时明确交接分支名，执行 `git fetch origin` 后用 `git switch --track origin/codex/experiment-baseline`，若已有本地分支直接 switch。start 不猜测分支。
- 合并前核对差异、实验依据与测试。保留有用的负结果和否决理由。代码用 feat、fix、test，笔记用 docs，进行中用 wip。
- 环境版本用注释标签 v0.2.0 等。学术节点可用 `git tag -a milestone/proposal -m "开题材料确认稿"`，确认后单独 `git push origin milestone/proposal`。不移动既有标签。标签只标记 Git 管理的内容，另行备份 Word、PDF 和数据。

## 附件与大文件

按[文献获取方案](literature/access.md)同步允许共享的题录。Word、PPT 等主稿使用获准且有版本历史的存储，关掉一端编辑器并等同步完成再换机。原始数据与实验产物见[材料管理](data/README.md)。切勿把整个 Git 仓库或正在使用的文献数据库文件交给同步盘双向同步。

## 个人附件通道

已授权同一个人 OneDrive 账号交换 [14 份 PDF](literature/catalog/attachments.csv)，限 P001–P003 和 P005–P008 的原件与译稿。Git 仅维护文件名和 SHA256。其余论文、受限材料、个人文件和缓存不传输。

两台电脑各设置一次。先确认本机使用同一获准的个人账号，等待 OneDrive 客户端同步 MastersThesis-PDF 文件夹。在已拉取本版工具的仓库根目录运行以下命令。

```powershell
python work.py attachments --folder onedrive
python work.py receive
python work.py attachments
```

- 完成本机设置后，`python work.py start` 在 Git 快进后接收缺失附件，`python work.py finish` 在检查通过后将清单所列文件补入通道。Git 仍需独立提交推送。第一次从旧版 start 更新时按上述命令单独接收。
- `python work.py send` 单独发送，`python work.py receive` 单独接收。通道文件以 SHA256 命名，接收后恢复原文件名。仅缺件时复制，不传播删除。重复执行可补齐中断的传输。检查通过仅表明本机副本一致，换机前确认 OneDrive 已上传完成。
- 同名不同内容会保留原件并报错。先把本机不同版本另存到 private/，确认保留策略后再移开冲突文件并重试。新增论文或更新译本先核授权，明确更新清单，发送并同步 Git。旧版本不会自动清理。
- 本机设置只写入 private/attachments-dir.txt。可用 `python work.py attachments --folder off` 停用，保留既有副本。另有获准的挂载目录时可用绝对路径替代 onedrive。不要将仓库本身放进同步目录。
