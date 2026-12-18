"""Render an offline, escaped reading list next to each export."""
from html import escape


def render(dest, query, records, summary):
    cards = []
    for i, p in enumerate(records, 1):
        links = "".join(f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{label} ↗</a>'
                        for label, url in [("题录入口", p.url), ("开放全文线索", p.oa)] if url)
        author = " · ".join(p.authors[:4]) + (" 等" if len(p.authors) > 4 else "")
        cards.append(f"""<article data-oa="{int(bool(p.oa))}">
        <small>{i:02}　{escape(p.year or '年份待核实')}　{escape(p.source)}</small>
        <h2>{escape(p.title or '题名待补')}</h2>
        <div>{escape(author)}</div><div>{escape(p.venue)}　{escape(p.doi or '无 DOI，请人工查重')}</div>
        <footer>{links}</footer></article>""")
    html = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline';base-uri 'none'">
<title>候选文献 · {escape(query)}</title>
<style>
*{{box-sizing:border-box}}body{{margin:0 auto;max-width:970px;padding:32px 5%;background:#f6f7f2;color:#183c39;font:15px/1.7 'Segoe UI','Microsoft YaHei',sans-serif;overflow-wrap:anywhere}}
header{{background:#123f3c;color:#fff;border-radius:16px;padding:24px 30px}}h1{{font-size:28px;margin:6px 0}}
header a,header small{{color:#ffe4aa}}a{{font-weight:600;color:#096453;text-underline-offset:4px}}
nav,footer{{display:flex;gap:16px;align-items:center;flex-wrap:wrap}}nav{{margin:20px 0}}input[type=search]{{border:1px solid #b0c5bb;border-radius:7px;padding:10px;flex:1;min-width:175px;font:inherit}}
article{{border:1px solid #d8e0d9;padding:20px 24px;background:white;margin:14px 0;border-radius:12px}}
small{{font-size:14px;color:#126657}}h2{{font-size:19px;margin:6px 0}}article div{{color:#546963}}footer{{margin-top:10px}}
</style><header><small>研究手册　/　候选文献　·　{dest.stem[:8]}</small>
<h1>{escape(query)}</h1><div>{escape(summary)}</div>
<p>按 DOI 合并后共 {len(records)} 条，题录与全文可用性待核实。</p>
<footer><a href="{dest.name}" download>筛选表 CSV</a><a href="{dest.stem}.ris" download>全部题录 RIS</a>
<a href="https://lib.bit.edu.cn/" target="_blank" rel="noopener">北理工图书馆 ↗</a></footer></header>
<nav><input type="search" aria-label="筛选候选文献" placeholder="查题名、作者、DOI 或来源">
<label><input type="checkbox"> 有开放全文线索</label><span aria-live="polite"></span></nav>
{''.join(cards)}<script>
const [query,oa]=document.querySelectorAll('input');
function update(){{
  let count=0;
  for(const a of document.querySelectorAll('article')){{
    a.hidden=(oa.checked && a.dataset.oa==='0') || !a.textContent.toLowerCase().includes(query.value.toLowerCase().trim());
    if(!a.hidden)count++;
  }}
  document.querySelector('span').textContent='显示 '+count+' 条';
}}
document.addEventListener('input',update);update();
</script></html>"""
    dest.with_suffix(".html").write_text(html, encoding="utf-8")
