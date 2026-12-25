"""S020. Exclude entire prior example conversations before sampling queries."""
from collections import Counter, defaultdict
from random import Random
import sqlite3
import json
import sys
from src.paired_baselines import api, data, cases, Examples, matched, prepare, WIDTH, run, interval, score
from src.strategy_pilot import words


def unused(train,dev):
    owners=defaultdict(set)
    for j,_,h,_ in train:
        owners[words(h)].add(j)
    bank=Examples([(h,y) for _,_,h,y in train])
    pool={k:[x for _,_,x,y in train if y==k] for k in range(1,9)}
    rng=Random(1801)
    prior=list(bank.fixed)
    for _,_,h,_ in Random(23).sample(dev,100):
        prior.extend(bank.groups(h)["E5"])
    for _,_,h,_ in cases():
        g=bank.groups(h)["E5"]
        prior.extend(g)
        prior.extend(matched(pool,g,rng))
    used={d for h,_ in prior for d in owners[words(h)]}
    return sorted({j for j,_,_,_ in train}-used)

ARMS="BRMNZ"


def design():
    train,dev,_=data()
    eligible=unused(train,dev)
    if len(eligible)!=352:
        raise ValueError("prior source drift")
    rng=Random(2001)
    selected=rng.sample(eligible,240)
    omit=set(eligible)
    source=[(h,y) for j,_,h,y in train if j not in omit]
    seen={words(h) for h,_ in source}
    seen.update(words(h) for _,_,h,_ in dev)
    candidates=defaultdict(list)
    for j,_,h,y in train:
        if j in omit:
            candidates[j].append((h,y))
    bank=Examples(source)
    pool={k:[x for x,y in source if y==k] for k in range(1,9)}
    seeds=[Random(2002),Random(2003)]
    rows=[]
    for d in selected:
        h,y=rng.choice([(h,y) for h,y in candidates[d] if words(h) not in seen])
        seen.add(words(h))
        retrieved=bank.groups(h)["E5"]
        groups={"R":retrieved}
        for k,r in zip("MN",seeds):
            groups[k]=matched(pool,retrieved,r)
        rows.append((d,y,h,groups))
    return rows


def batches(rows,arms):
    for start in range(0,len(rows),WIDTH):
        pos=(start//WIDTH)%len(arms)
        for k in arms[pos:]+arms[:pos]:
            b={}
            for i,(_,_,h,g) in enumerate(rows[start:start+WIDTH],start):
                b[f"S020-{k}-{i:03}"]=prepare("R" if k in g else "B",h,h,{"E5":g.get(k,[])})
            yield b


def consensus(group):
    label,n=Counter(y for h,y in group).most_common(1)[0]
    return label,n>=3


def report(db,rows):
    gold=[y for _,y,_,_ in rows]
    votes,gate=zip(*(consensus(g["R"]) for _,_,_,g in rows))
    print("cases",len(rows),"unique",len(set(r[0] for r in rows)),"gate",sum(gate))
    print("gold",Counter(gold))
    pred={"V":votes}
    for k in ARMS:
        result=db.execute("select prediction from charges where job like ? and status!='pending' order by job",(f"S020-{k}-%",)).fetchall()
        if len(result)!=len(rows):
            return
        pred[k]=[r[0] for r in result]
    pred["G"]=[r if go else b for go,r,b in zip(gate,pred["R"],pred["B"])]
    for k,v in pred.items():
        print(k,sum(y==p for y,p in zip(gold,v)),score(list(zip(gold,v))),v.count(None))
    for k,l in ("RB","RM","RN","RZ","GB","GR","ZB"):
        pairs=[(r[0],r[1],p,q) for r,p,q in zip(rows,pred[k],pred[l])]
        print(k+l,interval(pairs),sum(p==y!=q for d,y,p,q in pairs),
              sum(q==y!=p for d,y,p,q in pairs),sum(p!=q for d,y,p,q in pairs))
    for flag in (False,True):
        idx=[i for i,v in enumerate(gate) if v==flag]
        print("gate",flag,len(idx),{k:sum(pred[k][i]==gold[i] for i in idx) for k in pred})
    print("coverage vs hit",Counter((y in [t for _,t in g["R"]],y==p) for (_,y,_,g),p in zip(rows,pred["R"])))
    print(db.execute("select status,count(*),sum(micro) from charges group by status").fetchall())


if __name__=="__main__":
    db=sqlite3.connect(api.LEDGER.as_uri()+"?mode=rw",uri=True)
    rows=design()
    if sys.argv[1:]==["--live"]:
        run(db,rows,ARMS,factory=batches)
    if sys.argv[1:]==["--dry"]:
        count=0
        for b in batches(rows,ARMS):
            for job,v in b.items():
                _,k,i=job.split("-")
                d,y,h,g=rows[int(i)]
                obj=json.loads(v["messages"][1]["content"])
                assert obj["query"]==[list(t) for t in h] and set(obj)=={"query","examples"}
                assert len(obj["examples"])==(5 if k in "RMN" else 0)
                if k in "MN":
                    assert [z for _,z in g[k]]==[z for _,z in g["R"]]
                    assert not any(x==t for x,_ in g[k] for t,_ in g["R"])
                count+=1
        print("verified",count)
    report(db,rows)
