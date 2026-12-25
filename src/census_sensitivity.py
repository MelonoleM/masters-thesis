"""Offline S021 sample-size sensitivity with the same frozen predictions."""
from collections import Counter, defaultdict
from random import Random
from statistics import mean
from src.dev_census import api, split, sqlite3, words
from src.frozen_format import fresh, samples
from src.strategy_pilot import LABELS


def simulate(gold_b_r, trials=5000, size=240):
    rng=Random(2101)
    by_dialog=defaultdict(list)
    for d,y,b,r in gold_b_r:
        by_dialog[d].append((int(b==y),int(r==y)))
    population=[x for block in by_dialog.values() for x in block]
    for method in ("position","dialog"):
        b,r,diff=[],[],[]
        for _ in range(trials):
            if method=="position":
                sample=rng.sample(population,size)
            else:
                sample=[rng.choice(a) for a in by_dialog.values()]
            x,z=map(sum,zip(*sample))
            b.append(x)
            r.append(z)
            diff.append(z-x)
        def ranges(x):
            s=sorted(x)
            return [round(v/len(sample)*100,2) for v in (s[trials//40],mean(s),s[-trials//40-1])]
        print(method,len(sample),ranges(b),ranges(r),ranges(diff),
              "R wins/ties/losses",sum(t>0 for t in diff),diff.count(0),sum(t<0 for t in diff))


def analyze():
    db=sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)
    train,dev,filtered,seen=split()
    old=Random(23).sample(filtered,100)
    keys={(d,i) for d,i,h,y in old}
    keys.update((d,i) for i,d,h,y in fresh(samples()))
    if len(keys)!=161:
        raise ValueError("old windows")
    pred=dict(db.execute("select job,prediction from charges where job like 'S021-%' and status!='pending'"))
    if len(pred)!=2*len(dev):
        raise ValueError("incomplete")
    rows=[(d,y,pred[f"S021-B-{j:04}"],pred[f"S021-R-{j:04}"]) for j,(d,i,h,y) in enumerate(dev)]
    for k,name in enumerate(LABELS,1):
        t=[r for r in rows if r[1]==k]
        print(name,len(t),sum(b==y for d,y,b,r in t),sum(r==y for d,y,b,r in t),
              sum(b==k for d,y,b,r in rows),sum(r==k for d,y,b,r in rows))
    for flag in (True,False):
        t=[r for r,(d,i,h,y) in zip(rows,dev) if ((d,i) in keys)==flag]
        print("prior",flag,len(t),sum(b==y for d,y,b,r in t),sum(r==y for d,y,b,r in t))
    print("histogram of #positions per conversation",Counter(Counter(d for d,y,b,r in rows).values()))
    simulate(rows)


if __name__=="__main__":
    analyze()
