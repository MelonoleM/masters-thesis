"""S016 frozen forecast prompts. Never include the target response."""
import hashlib
from collections import defaultdict
from datetime import date
from src.api_audit import api, PRO, NAMES, samples, prompt, score, random, json, sys
from src.name_probe import names
from src.window_vectors import data

HASH = ("1a7bb16b0d3ef8f7502ffee23b5b8cfec31c011e6e71864cff1a29223441e471",
        "58e9f0dd57e9d872647b7015ac8a59562fbfecdc7511f2e3724a8d241958c245")


def frozen(h, named):
    m=prompt(h,[])
    if named:
        m=names(m)
    if hashlib.sha256(m[0]["content"].encode()).hexdigest()!=HASH[named]:
        raise ValueError("prompt drift")
    return m


def fresh(old):
    pool=defaultdict(list)
    seen={r[1] for r in old}
    for j,i,h,y in data()[1]:
        if j not in seen:
            pool[j].append((i,j,h,y))
    if len(pool)!=61 or sum(map(len,pool.values()))!=650:
        raise ValueError("split drift")
    rng=random.Random(1601)
    return [rng.choice(pool[j]) for j in sorted(pool)]


def interval(rows):
    diffs=defaultdict(list)
    for d,y,p,q in rows:
        diffs[d].append(int(y==p)-int(y==q))
    rng=random.Random(512)
    vals=[]
    for _ in range(5000):
        a=rng.choices(list(diffs.values()),k=len(diffs))
        vals.append(sum(map(sum,a))/sum(map(len,a)))
    return sorted(vals)[125],sorted(vals)[4874]


def main(mode):
    old=samples()
    new=mode in ("new","--live-new")
    rows=fresh(old) if new else old
    if not api.LEDGER.is_file():
        raise RuntimeError("ledger missing")
    db=api.sqlite3.connect(api.LEDGER)
    client=api.http.client.HTTPSConnection("api.deepseek.com",timeout=45)
    results=defaultdict(list)
    arms=["FD","FN","PD","PN"] if new else ["FN"]
    for i,(_,d,h,y) in enumerate(rows):
        j=i%len(arms)
        for arm in arms[j:]+arms[:j]:
            model=PRO if arm[0]=="P" else api.MODEL
            named=arm[1]=="N"
            job=f"S016-{int(new)}-{arm}-{i:03}"
            m=frozen(h,named)
            if mode in ("--live-old","--live-new"):
                key=api.os.environ["DEEPSEEK_API_KEY"]
                if api.date.today()!=date(2026,12,24):
                    raise RuntimeError("recheck prices")
                if api.reserve(db,job,model):
                    start=api.time.monotonic()
                    body=json.dumps(dict(model=model,messages=m,thinking={"type":"disabled"},temperature=0,max_tokens=32,stream=False))
                    client.request("POST","/chat/completions",body,{"Authorization":"Bearer "+key,"Content-Type":"application/json"})
                    r=client.getresponse()
                    if r.status!=200:
                        raise RuntimeError(r.status)
                    reply=json.loads(r.read())
                    c=reply["choices"][0]
                    if named:
                        raw=c["message"]["content"].strip()
                        c["message"]["content"]=str(NAMES.index(raw)+1) if raw in NAMES else ""
                    reasoning=bool(c["message"].get("reasoning_content"))
                    db.execute("insert into audit15 values(?,?,?,?)",(job,reply["model"],reasoning,c["finish_reason"]))
                    api.settle(db,job,reply,round(1000*(api.time.monotonic()-start)),model)
                    if reasoning or model!=reply["model"]:
                        raise RuntimeError("unexpected mode or model")
            row=db.execute("select prediction from charges where job=? and status!='pending'",(job,)).fetchone()
            if row:
                results[arm].append((y,row[0]))
        if not new:
            results["FD"].append((y,db.execute("select prediction from charges where job=?",(f"S015-F-{i:03}",)).fetchone()[0]))
    client.close()
    for k,v in results.items():
        print(k,len(v),score(v),sum(p is None for y,p in v))
    for model in ("F","P"):
        a,b=results[model+"N"],results[model+"D"]
        if len(a)==len(b)==len(rows):
            paired=[(r[1],y,p,q) for r,(y,p),(_,q) in zip(rows,a,b)]
            print(model,interval(paired),sum(p==y!=q for d,y,p,q in paired),sum(q==y!=p for d,y,p,q in paired))
    print(db.execute("select status,count(*),sum(micro) from charges group by status").fetchall())


if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)==2 else "old")
