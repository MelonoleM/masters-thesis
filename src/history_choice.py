"""S019 within-dialogue history selection on existing development prefixes."""
import random
import sqlite3
from sys import argv
from src.paired_baselines import api, cases, interval, prepare, score, run
from src.strategy_pilot import words

STOP=set("i you he she we they a an the it my your me his her is are am was were be been to of and but so with do did that this in on for or have has at as if not can just very what how there s t m re ll ve".split())


def choices(i,history):
    if len(history)<=8:
        raise ValueError("no alternative block")
    q=set(words(history[-4:]))-STOP
    def rank(start):
        w=set(words(history[start:start+4]))-STOP
        return len(q&w)/max(1,len(q|w)),start
    starts=range(len(history)-7)
    k=max(starts,key=rank)
    return dict(K=k,U=random.Random(1900+i).choice(starts),O=0,H=len(history)-8)


def windows(rows,arms):
    from src.paired_baselines import WIDTH
    for n in range(0,len(rows),WIDTH):
        j=(n//WIDTH)%len(arms)
        for k in arms[j:]+arms[:j]:
            batch={}
            for i,(_,_,h,full) in rows[n:n+WIDTH]:
                start=choices(i,full)[k]
                batch[f"S019-{k}-{i:03}"]=prepare("B",full[start:start+4]+h,full,{})
            yield batch


def main(live):
    rows=[(i,r) for i,r in enumerate(cases()) if len(r[-1])>8]
    db=sqlite3.connect(api.LEDGER.as_uri()+"?mode=rw",uri=True)
    print("sample",len(rows))
    picks=[choices(i,r[-1]) for i,r in rows]
    print("same as K", {k:sum(p[k]==p["K"] for p in picks) for k in "UOH"})
    if live:
        run(db,rows,"KUO",factory=windows)
    out={}
    for k in "KUOHB":
        v=[]
        for i,(d,y,_,_) in rows:
            prefix="S018" if k in "HB" else "S019"
            r=db.execute("select prediction,tokens_in from charges where job=? and status!='pending'",(f"{prefix}-{k}-{i:03}",)).fetchone()
            if r:
                v.append((d,y,*r))
        if len(v)==len(rows):
            out[k]=v
            print(k,score([(y,p) for d,y,p,t in v]),sum(t for d,y,p,t in v)/len(v))
    for a,b in ("KU","KH","KB","OH","OB","UH"):
        if a in out and b in out:
            pairs=[(d,y,p,q) for (d,y,p,_),(_,_,q,_) in zip(out[a],out[b])]
            print(a,b,interval(pairs),sum(p==y!=q for d,y,p,q in pairs),sum(q==y!=p for d,y,p,q in pairs))
    print(db.execute("select status,count(*),sum(micro) from charges group by status").fetchall())


if __name__=="__main__":
    main(argv[1:]==["--live"])
