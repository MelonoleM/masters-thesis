"""S021 all eligible development turns, grouped by conversation."""
from collections import Counter, defaultdict
from random import Random
import sys
import sqlite3
from statistics import mean
from src.window_vectors import read_split
from src.strategy_pilot import cases, words
from src.paired_baselines import prepare, api, Examples, score, interval, run
from src.transfer_check import unused

BLOCK=24


def split():
    raw=list(read_split("D001"))
    Random(42).shuffle(raw)
    train=list(cases(raw[:1040]))
    dev=list(cases(raw[1040:1170]))
    seen={words(h) for _,_,h,_ in train}
    filtered=[r for r in dev if words(r[2]) not in seen]
    if (len(train),len(dev),len(filtered))!=(11714,1482,1445):
        raise ValueError("split mismatch")
    return train,dev,filtered,seen


def batches(rows,arms):
    train,_,filtered,_=split()
    omit=set(unused(train,filtered))
    if len(omit)!=352:
        raise ValueError("prior sources changed")
    bank=Examples([(h,y) for d,_,h,y in train if d not in omit])
    index=defaultdict(set)
    for i,(h,_) in enumerate(bank.train):
        index[words(h)].add(i)
    for start in range(0,len(rows),BLOCK):
        groups={}
        for i,(_,_,h,_) in enumerate(rows[start:start+BLOCK],start):
            g=bank.groups(h,excluded=index.get(words(h),()))
            if any(words(x)==words(h) for x,_ in g["E5"]):
                raise ValueError("duplicate")
            groups[i]=(h,g)
        for k in (arms if start//BLOCK%2==0 else arms[::-1]):
            yield {f"S021-{k}-{i:04}":prepare(k,h,h,g) for i,(h,g) in groups.items()}


def summarize(rows):
    print("n",len(rows),"dialogs",len(set(x[0] for x in rows)))
    for k,pos in (("B",3),("R",2)):
        correct=defaultdict(list)
        for r in rows:
            correct[r[0]].append(r[1]==r[pos])
        print(k,score([(r[1],r[pos]) for r in rows]),"equal",mean(mean(a) for a in correct.values()),
              "invalid",sum(r[pos] is None for r in rows))
    print("diff CI",interval(rows),"gain loss",sum(p==y!=q for _,y,p,q in rows),
          sum(q==y!=p for _,y,p,q in rows))


def main(mode):
    db=sqlite3.connect(api.LEDGER.as_uri()+"?mode=rw",uri=True)
    train,dev,filtered,seen=split()
    for part in (train,dev,filtered):
        print(len(part),Counter(r[3] for r in part))
    if mode=="--dry":
        print("requests",sum(len(v) for v in batches(dev,"BR")))
    if mode=="--live":
        run(db,dev,"BR",factory=batches,width=BLOCK)
    actual=dict(db.execute("select job,prediction from charges where job like 'S021-%' and status!='pending'"))
    print("completed",len(actual))
    if len(actual)==2*len(dev):
        rows=[(d,y,actual[f"S021-R-{i:04}"],actual[f"S021-B-{i:04}"]) for i,(d,_,h,y) in enumerate(dev)]
        summarize(rows)
        summarize([r for r,t in zip(rows,dev) if words(t[2]) not in seen])
        print(db.execute("select substr(job,6,1),status,count(*),sum(micro) from charges where job like 'S021-%' group by 1,2").fetchall())


if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)==2 else "")
