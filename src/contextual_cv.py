"""S026. Measure contextual recognition, retrieval, and final prediction separately."""
import argparse
from collections import Counter
from contextlib import closing
import sqlite3

from src.contextual_tags import api, job, recognize, run, saved
from src.group_cv import (Pool, comparison, describe, labels, parts, prepare, results,
                          train_rows, trajectory, words)


def summarize(name, rows, preds, x, y):
    print(name,len(rows), x,describe(rows,preds,x), y,describe(rows,preds,y),
          "paired",comparison(rows,preds,x,y),flush=True)


def diagnostics(data, rows, old, new):
    reference = labels(data)
    if old.keys()!=new.keys() or any(old[k]!=new[k] for k in old if k[1]==0):
        raise ValueError("not paired")
    sample = [(d,i,None,reference[d,i]) for d,i in sorted(old)]
    pair = {k:{"P":old[k],"C":new[k]} for k in old}
    if sum(old[k]==reference[k] for k in old)!=2395:
        raise ValueError("old accuracy")
    summarize("recognition",sample,pair,"C","P")
    summarize("nonopening",[r for r in sample if r[1]],pair,"C","P")
    print("fold tag hits",[(len(v),describe(v,pair,"P")[0],describe(v,pair,"C")[0])
                           for _,_,v in parts(data,sample)])
    print("label n/P/C",[(k,len(v),describe(v,pair,"P")[0],describe(v,pair,"C")[0])
                         for k in range(1,9) if (v:=[r for r in sample if r[-1]==k])])
    flags = {}
    for row in rows:
        g = trajectory(row,reference)
        p,c = trajectory(row,old),trajectory(row,new)
        flags[row[:2]] = {"P":p==g,"C":c==g,"LP":p[-1]==g[-1],"LC":c[-1]==g[-1]}
    samples = [(d,i,None,True) for d,i,h,y in rows]
    for a,b in (("C","P"),("LC","LP")):
        print("paths",a,b,sum(v[a] for v in flags.values()),sum(v[b] for v in flags.values()),
              comparison(samples,flags,a,b),flush=True)


def source(previous,text,current):
    if current == previous:
        return "P"
    if current == text:
        return "T"
    return "new"


def retrieve(data,rows,old,new):
    items,origins,queries = [],{},[]
    for fold,train,valid in parts(data,rows):
        pool = Pool(train)
        if len(train)!=832 or len(valid)+len(pool.docs)!=2476:
            raise ValueError("fold mismatch")
        for row in valid:
            d,i,h,_ = row
            p,c = trajectory(row,old),trajectory(row,new)
            original = pool.select(h,p)
            updated = original if p==c else pool.select(h,c)
            if updated["T"]!=original["T"]:
                raise ValueError("changed text baseline")
            picks = {"T":original["T"],"P":original["A"],"C":updated["A"]}
            q = words(h)
            if any(len(ex)!=5 or any(words(x)==q for x,v in ex) for ex in picks.values()):
                raise ValueError("incorrect eligibility")
            origins[d,i] = source(picks["P"],picks["T"],picks["C"])
            if origins[d,i]=="new":
                queries.append(((d,i),h,picks["C"]))
            items.append(((d,i),h,picks,pool.major,pool.next.get(c[-1],pool.major),
                          pool.next.get(p[-1],pool.major)))
    if len(origins)!=2476 or len(queries)>2476:
        raise ValueError("query count")
    print("sources",Counter(origins.values()),flush=True)
    return items,origins,queries


WIDTH = 24


def batches(queries,arms):
    for start in range(0,len(queries),WIDTH):
        yield {job("A",key):prepare("R",h,h,{"E5":examples})
               for key,h,examples in queries[start:start+WIDTH]}


def offline(data,rows,items):
    refs = {r[:2]:r[-1] for r in rows}
    out = {}
    ranks = {}
    for key,h,picks,major,tc,tp in items:
        record = {"transP":tp,"transC":tc}
        rr = {}
        for k,examples in picks.items():
            ys = [y for x,y in examples]
            count = Counter(ys)
            record["vote"+k] = min(count,key=lambda v:(-count[v],v))
            record["first"+k] = count.most_common(1)[0][0]
            rr[k] = ys.index(refs[key])+1 if refs[key] in ys else 0
        out[key] = record
        ranks[key] = rr
    if [describe(rows,out,k)[0] for k in ("voteT","voteP","transP")]!=[573,586,645]:
        raise ValueError("failed to reconstruct S024")
    for a,b in [("voteC","voteP"),("voteC","voteT"),("firstC","firstP"),("transC","transP")]:
        summarize("offline",rows,out,a,b)
    print("vote P/C hits",[(describe(v,out,"voteP")[0],describe(v,out,"voteC")[0])
                           for _,_,v in parts(data,rows)])
    for k in "TPC":
        rr = [v[k] for v in ranks.values()]
        print("rank",k,rr.count(1),sum(bool(t) for t in rr),
              round(sum(1/t for t in rr if t)/len(rr),5))
    for limit in (1,5):
        binary = {k:{a:0<r<=limit for a,r in v.items()} for k,v in ranks.items()}
        print("rank contrast",limit,comparison([(d,i,h,True) for d,i,h,y in rows],binary,"C","P"))


def downstream(db, data,rows,origins,queries,live):
    keys = list(origins)
    old = results(db,"A",keys)
    text = results(db,"T",keys)
    preds = {k:{"P":old[k],"T":text[k]} for k in keys}
    if [describe(rows,preds,k)[0] for k in ("T","P")]!=[507,508]:
        raise ValueError("unexpected baseline")
    if live:
        extra = db.execute("select count(*) from s026_transport").fetchone()[0]
        if 4287+extra+len(queries)>6763:
            raise ValueError("S026 attempt ceiling")
        run(db,queries,"A",factory=batches,width=WIDTH)
    actual = saved(db,"A",[k for k,_,_ in queries])
    for k,role in origins.items():
        preds[k]["C"] = actual[k] if role=="new" else preds[k][role]
    for f,_,valid in parts(data,rows):
        print("fold",f+1,len(valid),[describe(valid,preds,k)[0] for k in "TPC"])
    summarize("flash",rows,preds,"C","P")
    summarize("flash",rows,preds,"C","T")
    print("ledger",db.execute("select substr(job,6,1),status,count(*),sum(micro) from charges where job like 'S026-%' group by 1,2").fetchall())


    return preds


def mechanisms(rows, data, old, new, preds, items):
    """Post hoc label-error strata. Validation labels never drive ranking."""
    gold = labels(data)
    old_votes = {}
    new_votes = {}
    for key,h,picks,_,_,_ in items:
        for k,dest in (("P",old_votes),("C",new_votes)):
            votes = Counter(y for _,y in picks[k])
            dest[key] = min(votes,key=lambda v:(-votes[v],v))
    buckets = {}
    for row in rows:
        d,i,h,y = row
        p,c,g = [trajectory(row,v) for v in (old,new,gold)]
        diff = sum(a==b for a,b in zip(c,g))-sum(a==b for a,b in zip(p,g))
        status = ("unchanged" if p==c else "better" if diff>0 else "worse" if diff<0 else "flat")
        counts = buckets.setdefault(status,[0]*5)
        for j,z in enumerate([True,old_votes[d,i]==y,new_votes[d,i]==y,
                              preds[d,i]["P"]==y,preds[d,i]["C"]==y]):
            counts[j]+=z
    print("diagnostic n,vote P/C,flash P/C",buckets)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",nargs="?",default="report",choices=["report","offline","live"])
    args = parser.parse_args()
    uri = api.LEDGER.as_uri()+("?mode=rw" if args.mode=="live" else "?mode=ro")
    data,rows = train_rows()
    with closing(sqlite3.connect(uri,uri=True)) as db:
        old,new = recognize(db,data,rows)
        diagnostics(data,rows,old,new)
        items,origins,queries = retrieve(data,rows,old,new)
        offline(data,rows,items)
        if args.mode!="offline":
            predictions = downstream(db,data,rows,origins,queries,args.mode=="live")
            mechanisms(rows,data,old,new,predictions,items)


if __name__=="__main__":
    main()
