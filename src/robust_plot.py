"""Plot S036 aggregate fold tradeoffs, no raw samples."""
from pathlib import Path
import json
from src.robust_cv import METHODS, SEEDS, np


def plot(records,path):
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import FontProperties
    mpl.rcParams.update({"font.family":FontProperties(fname="C:/Windows/Fonts/msyh.ttc").get_name(),
                         "axes.unicode_minus":False, "text.color":"#142d40"})
    fig = plt.figure(figsize=(12,9.4),facecolor="#f7fafb")
    fig.text(.055,.942,"策略校正怎样影响前三命中率？",fontsize=21,weight="bold")
    fig.text(.055,.901,"每行 25 个外折  ·  相对同组未校正结果  ·  单位为百分点  ·  竖虚线表示总体降幅 0.5 的容差",fontsize=11)
    labels = {"old":"原平均约束","b025":"固定 0.025","b05":"固定 0.05","b10":"固定 0.10",
              "b15":"固定 0.15","L":"逐折约束","H":"逐折约束＋最差折优先",
              "F":"最差折优先＋细网格","G":"只替换第三名","g01":"固定概率差 0.01"}
    for key,title,bottom in (("C","无检索",.516),("M","有检索",.098)):
        group = [v for rec in records for v in rec[key]]
        def counts(field):
            return np.array([v[field] for v in group])
        def change(field,n):
            h = counts(field)
            delta = h-h[:,[0]]
            return 100*delta/counts(n)[:,None],100*delta.sum(0)/counts(n).sum()
        x,xmean = change("hits","n")
        y,ymean = change("rhits","rare")
        ax = fig.add_axes([.257,bottom,.435,.309],facecolor="white")
        ax.set(xlim=(-1.55,1.15),ylim=(9.5,-.5),yticks=range(10),yticklabels=list(labels.values()))
        ax.tick_params(length=0,pad=7,labelsize=10,labelcolor="#19354a")
        for s in ax.spines.values():
            s.set_visible(False)
        ax.axvline(-.5,color="#aa5125",ls="--",lw=1.2)
        ax.axvline(0,color="#92a3af",lw=1)
        for xpos,text in [(-.46,title),(.18,"整体变化分布"),(1.12,"整体均值"),(1.36,"少数类均值"),(1.58,"达标折数")]:
            ax.text(xpos,1.06,text,transform=ax.transAxes,ha="left" if xpos<0 else "center",
                    fontsize=11,weight="bold")
        for i,k in enumerate(labels):
            j = METHODS.index(k)
            a,b = x[:,j],y[:,j]
            ok = (a>=-.5)&(b>0)
            ax.axhline(i+.5,color="#e8eef1",lw=.8)
            ax.scatter(a,i+np.tile(np.linspace(-.21,.21,5),5),s=16,
                       c=np.where(ok,"#008675","#d2682d"),alpha=.75,linewidths=0)
            for xpos,text in [(1.12,f"{xmean[j]:+.2f}"),(1.36,f"{ymean[j]:+.2f}"),(1.58,f"{ok.sum()}/25")]:
                ax.text(xpos,i,text,transform=ax.get_yaxis_transform(),ha="center",va="center",fontsize=10)
    fig.text(.055,.024,"绿色表示整体降幅不超过 0.5 且少数类覆盖提高，橙色表示未同时满足。重复划分共享训练对话。",fontsize=10)
    path.parent.mkdir(exist_ok=True,parents=True)
    fig.savefig(path,dpi=160)
    plt.close(fig)


if __name__=="__main__":
    plot([json.loads(Path(f"studies/S036-{s}.json").read_text()) for s in SEEDS],
         Path("outputs/S036.png"))
