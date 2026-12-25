"""S028. Rebuild all scores locally and export fold contrasts, without API access."""
import json
from pathlib import Path
from contextlib import closing
import sqlite3

from src.soft_flash_cv import (train_rows, parts, api, planning, recognize,
                               read_predictions, describe, contrast)


def export():
    data,rows = train_rows()
    with closing(sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)) as db:
        table,tasks = planning(data,rows,*recognize(db,data,rows))
        preds = read_predictions(db,table,tasks,True)
    panels = []
    for a,b in ("ST","FT","DT","DF"):
        panel = []
        for valid in [v for _,_,v in parts(data,rows)]+[rows]:
            gain,loss,delta,lo,hi,lower,upper = contrast(valid,preds,a,b)
            panel.append(dict(n=len(valid),a=describe(valid,preds,a),
                              b=describe(valid,preds,b),delta=delta,lo=lo,hi=hi,
                              gain=gain,loss=loss,adjusted=[lower,upper]))
        panels.append(panel)
    out = Path("outputs/S028.html")
    out.parent.mkdir(exist_ok=True)
    out.write_text(PAGE.replace("DATA_HERE",json.dumps(panels)),encoding="utf8")
    print(out)


PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DeepSeek Flash · 训练集五折对照</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#f5f5ee;color:#183436;font:16px/1.65 system-ui,'Microsoft YaHei',sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1080px;margin:auto;padding:36px 22px}header{border-top:5px solid #20554f;padding-top:18px}
strong,h1{letter-spacing:.01em}h1{line-height:1.25;margin:12px 0 10px;font-size:clamp(25px,4vw,39px)}
small,p{color:#426363}button{font:inherit;font-size:15px;cursor:pointer;padding:8px 14px;margin:0 4px 7px 0;color:#20554f;border:1px solid #99b5ac;background:transparent;border-radius:6px}
button[aria-pressed=true]{background:#20554f;color:white}article{background:white;padding:20px;margin:12px 0;border-radius:8px}
.grid{display:flex;flex-wrap:wrap;gap:12px 5%;margin:16px 0 22px}b{display:block;font-size:27px}
table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:15px}td,th{text-align:right;padding:11px 9px;border-bottom:1px solid #dce8e2}
th{background:#eef4f0;font-size:14px}td:first-child,th:first-child{text-align:left}tbody tr:last-child{font-weight:700;background:#f4f7f3}
.graph{min-width:176px;width:24%;position:relative;background:linear-gradient(90deg,transparent 49.7%,#adc6bf 49.7% 50.3%,transparent 50.3%)}
i{display:block;position:absolute;top:50%;height:3px}i.dot{width:11px;height:11px;border-radius:50%;transform:translate(-50%,-4px)}
.scroll{overflow-x:auto}footer{font-size:14px;color:#44625d}.legend{text-align:center;font-size:13px}
</style>
<main><header><strong>ESConv　 /　 S028　 /　 训练集内验证</strong>
<h1>重排序能提高 DeepSeek 的预测准确率吗？</h1>
<p>1,040 段对话按整段分折。每次用 832 段建库、208 段验证。共 793 段含连续回复，每个目标只计一次。</p></header>
<nav></nav><article aria-live="polite"><div id="note"></div><div class="grid"></div>
<div class="scroll"><table><thead></thead><tbody></tbody></table></div>
<p class="legend">横线为差值的 95% 配对区间，圆点为估计值，竖线为零。向右表示新方案准确率更高。单位为百分点。</p>
<div id="details"></div></article>
<footer>主比较使用 DeepSeek Flash。案例均来自其他四折，按英文词序排除同文窗口。对照为文本 BM25。四种输入都用相同的五例提示，完全相同的输入复用既有模型输出。<br>
区间按对话重采样 5,000 次，固定已有预测。各折建库数据重叠，结果不等于五次独立测试。判据为五折均正且校正后合并区间下限大于零。未使用正式测试集。</footer></main>
<script>
const panels=DATA_HERE;
const titles=['软策略匹配','固定融合','自适应重排序','自适应与固定融合'];
const notes=['用其他四折的识别误差估计八类策略概率，按近期加权相似度选例。','文本相似度和软策略相似度各占一半。','根据历史策略的估计置信度调整文本和轨迹权重。','两种融合方式的直接比较，作为辅助诊断。'];
const fmt=x=>x.toFixed(2), sign=x=>(x>0?'+':'')+fmt(x), pct=(n,d)=>fmt(n/d*100)+'%';
const q=s=>document.querySelector(s);
function render(k){
 const data=panels[k], r=data[5], pos=data.slice(0,5).filter(x=>x.delta>0).length;
 document.querySelectorAll('button').forEach((b,i)=>b.setAttribute('aria-pressed',i===k));
 q('#note').textContent=notes[k];
 q('.grid').innerHTML=[['正向折数',pos+' / 5'],['合并差值',sign(r.delta)],['纠正 / 新错',r.gain+' / '+r.loss],['稳定性判据',k===3?'辅助项':pos===5&&r.adjusted[0]>0?'达到':'未达到']].map(([l,x])=>'<div><small>'+l+'</small><b>'+x+'</b></div>').join('');
 const scale=Math.max(...data.map(x=>Math.max(Math.abs(x.lo),Math.abs(x.hi))))*1.14;
 q('thead').innerHTML='<tr>'+['折','题数',k===3?'固定':'文本',titles[Math.min(2,k)],'差值','差值与区间','95% 区间'].map(x=>'<th>'+x+'</th>').join('')+'</tr>';
 const place=x=>50+50*x/scale;
 q('tbody').innerHTML=data.map((x,j)=>{
 const col=x.delta>=0?'#04756f':'#b34b25';
 return '<tr><td>'+(j===5?'合并':j+1)+'</td><td>'+x.n+'</td><td>'+pct(x.b[0],x.n)+'</td><td>'+pct(x.a[0],x.n)+'</td><td style="color:'+col+'">'+sign(x.delta)+'</td><td class="graph"><i style="background:'+col+';left:'+place(x.lo)+'%;width:'+(place(x.hi)-place(x.lo))+'%"></i><i class="dot" style="background:'+col+';left:'+place(x.delta)+'%"></i></td><td>['+sign(x.lo)+', '+sign(x.hi)+']</td></tr>'
 }).join('');
 q('#details').textContent='从对照组到新方案，答对题数从 '+r.b[0]+' 变为 '+r.a[0]+'，八类 Macro-F1 从 '+fmt(r.b[2])+'% 变为 '+fmt(r.a[2])+'%，对话等权准确率从 '+fmt(r.b[3])+'% 变为 '+fmt(r.a[3])+'%。'+(k===3?'':' 三项主比较校正后，合并差值的 98.33% 区间为 ['+sign(r.adjusted[0])+', '+sign(r.adjusted[1])+'] 个百分点。');
}
titles.forEach((t,i)=>{const b=document.createElement('button');b.textContent=t;b.onclick=()=>render(i);q('nav').append(b)});render(0);
</script></html>"""


if __name__=="__main__":
    export()
