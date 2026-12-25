"""S025. Compare annotated and recognized histories on S024 folds, offline only."""
from collections import Counter
from contextlib import closing
from statistics import mean
import sqlite3

from src.group_cv import (api, comparison, describe, history, parts, train_rows)
from src.history_tags import history_keys
from src.strategy_suffix import Pool, vote, words, LABELS


def paths(d, i, h, dialog, tags):
    """No query target or later messages are accepted in the supplied prefix."""
    if len(dialog) != i or len(h) != min(i, 4) or not h or h[-1][0] != "supporter":
        raise ValueError("invalid prefix")
    if [(m["speaker"],m["content"]) for m in dialog[-4:]] != h:
        raise ValueError("history mismatch")
    keys = history_keys((d,i,h,None))
    p = tuple(tags[k] for k in keys)
    g = tuple(LABELS.index(dialog[j]["annotation"]["strategy"])+1 for _,j in keys)
    return {"P":p, "G":g, "last":p[:-1]+g[-1:], "earlier":g[:-1]+p[-1:]}


def retrieve(pool, h, variants):
    cache = {}
    result = {}
    for arm, path in variants.items():
        if path not in cache:
            cache[path] = pool.select(h,path)
        picks = cache[path]
        if "T" in result and result["T"] != picks["T"]:
            raise ValueError("unstable BM25")
        result["T"] = picks["T"]
        result[arm] = picks["A"]
        if arm in ("P","G"):
            result["single"+arm] = picks["L"]
    q = words(h)
    if any(len(group)!=5 or any(words(x)==q for x,y in group) for group in result.values()):
        raise ValueError("invalid candidates")
    return result


def measure(group, y):
    labels = [v for _,v in group]
    rank = labels.index(y)+1 if y in labels else 0
    return (vote(labels),Counter(labels).most_common(1)[0][0],rank)


def evaluate(data,rows,tags):
    predictions, ranks, flags = {}, {}, {}
    for fold,train,valid in parts(data,rows):
        pool = Pool(train)
        if len(train)!=832 or len(pool.docs)+len(valid)!=2476:
            raise ValueError("unexpected split")
        for d,i,h,y in valid:
            path = paths(d,i,h,data[d]["dialog"][:i],tags)
            cases = retrieve(pool,h,path)
            exact = path["P"]==path["G"]
            if exact and cases["P"]!=cases["G"]:
                raise ValueError("same history, different picks")
            flags[d,i] = (exact, cases["P"]==cases["G"], path["P"][-1]==path["G"][-1])
            out, rank = {}, {}
            for arm, group in cases.items():
                out[arm],out["first"+arm],rank[arm] = measure(group,y)
            for k in ("P","G"):
                out["trans"+k] = pool.next.get(path[k][-1],pool.major)
            predictions[d,i],ranks[d,i] = out,rank
    return predictions,ranks,flags


def coverage(rows,ranks,a,b,depth):
    def hit(key,k):
        return int(0<ranks[key][k]<=depth)
    preds = {key:{k:hit(key,k) for k in (a,b)} for key in ranks}
    return comparison([(d,i,h,1) for d,i,h,y in rows],preds,a,b)


def main():
    data,rows = train_rows()
    with closing(sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)) as db:
        tags = history(db,rows,False)
    preds,ranks,flags = evaluate(data,rows,tags)
    print("flags: exact, identical examples, last matches",Counter(flags.values()))
    base = [describe(rows,preds,k)[0] for k in ("T","P","singleP","transP","firstP")]
    if base!=[573,586,524,645,590] or sum(f[0] for f in flags.values())!=764:
        raise ValueError("S024 control mismatch")
    arms = ("T","P","G","last","earlier","singleP","singleG","transP","transG",
            "firstT","firstP","firstG")
    print("fold counts",arms)
    for fold,_,valid in parts(data,rows):
        print(fold+1,len(valid),[describe(valid,preds,k)[0] for k in arms])
    print("correct, acc, macro, equal; hit1, hit5, MRR")
    for k in arms:
        rr = [r[k] for r in ranks.values() if k in r]
        print(k,describe(rows,preds,k), (rr.count(1),sum(bool(i) for i in rr),
            round(mean(1/i if i else 0 for i in rr),5)) if rr else "")
    for a,b in (("G","P"),("G","T"),("firstG","firstP"),("firstG","firstT"),
                ("last","P"),("earlier","P"),("G","singleG"),("transG","transP")):
        print(a,b,comparison(rows,preds,a,b))
        if a=="G" and b in ("T","P"):
            for depth in (1,5):
                print("hit",depth,coverage(rows,ranks,a,b,depth))
    for name,which in (("exact",0),("last",2)):
        for val in (True,False):
            part = [r for r in rows if flags[r[:2]][which]==val]
            print(name,val,len(part),[describe(part,preds,k)[0] for k in ("T","P","G")],
                  comparison(part,preds,"G","P"))


if __name__=="__main__":
    main()
