"""S029. Offline decomposition. No requests, no use of holdout predictions."""
from collections import Counter, defaultdict
from contextlib import closing
from math import comb
from random import Random
import sqlite3

from src.soft_flash_cv import planning, read_predictions
from src.soft_cv import select
from src.group_cv import api, train_rows, parts, labels, words
from src.contextual_tags import recognize
from src.strategy_suffix import Pool, trajectory, vote, interval
from src.history_tags import load
from src.unified_dev import groups, paired, read_split


def tally(values):
    # Dialogue ID, reference, treatment, control
    correct = sum(y==a for d,y,a,b in values)
    base = sum(y==b for d,y,a,b in values)
    gain = sum(a==y!=b for d,y,a,b in values)
    loss = sum(b==y!=a for d,y,a,b in values)
    return (len(values),base,correct,gain,loss)


def stats(v):
    return tally(v),[round(100*x,2) for x in interval(v)]


def majority(five):
    label,n = Counter(five).most_common(1)[0]
    return label if n>=3 else None


def random_hits(n,m):
    return 1-comb(n-m,5)/comb(n,5)


def random_control(data,rows):
    expected = []
    for _,train,valid in parts(data,rows):
        pool = Pool(train)
        freq = Counter(y for h,y in pool.docs)
        removed = Counter(pool.keys)
        labels_removed = Counter((w,y) for w,(_,y) in zip(pool.keys,pool.docs))
        for _,_,h,y in valid:
            k = words(h)
            n,m = len(pool.docs)-removed[k],freq[y]-labels_removed[k,y]
            expected.append((random_hits(n,m),m/n,5*m/n))
    print("random expected coverage, top1, target count",list(map(sum,zip(*expected))))


def detail(rows,preds,picks,k,base):
    pairs = [(d,y,preds[d,i][k],preds[d,i][base],picks[d,i][k]) for d,i,h,y in rows]
    by_count = []
    for t in range(4):
        subset = [(d,y,a,b) for d,y,a,b,five in pairs if min(five.count(y),3)==t]
        by_count.append(tally(subset))
    strong = [(d,majority(f),a,b) for d,y,a,b,f in pairs if majority(f)]
    print(k,"by count 0/1/2/3+",by_count)
    print("majority n,correct,align",len(strong),sum(y==majority(f) for d,y,a,b,f in pairs),
          stats(strong) if strong else None)
    override = [(d,y,majority(f) or a,a) for d,y,a,b,f in pairs]
    print("post hoc override",stats(override))
    print("correct/incorrect majority",[
        tally([(d,y,a,b) for d,y,a,b,f in pairs if majority(f) and (majority(f)==y)==ok])
        for ok in (True,False)])
    print("total,coverage,first,target count,distinct sum",stats([v[:4] for v in pairs]),
          sum(y in f for d,y,a,b,f in pairs),sum(y==f[0] for d,y,a,b,f in pairs),
          sum(f.count(y) for d,y,a,b,f in pairs),sum(len(set(f)) for d,y,a,b,f in pairs))
    if base=="T":
        by = []
        for a,b in [(False,True),(True,False),(True,True),(False,False)]:
            sub = [(d,y,preds[d,i][k],preds[d,i][base]) for d,i,h,y in rows
                   if (y in picks[d,i][base])==a and (y in picks[d,i][k])==b]
            by.append(stats(sub))
        print("added/lost/both/neither",by)
        print("cover delta",stats([(d,True,y in picks[d,i][k],y in picks[d,i][base])
                                   for d,i,h,y in rows]))


def dev(db):
    rows = groups()[1]
    data = list(read_split("D001"))
    Random(42).shuffle(data)
    pool = Pool(data[:1040])
    tags = load(db,rows)
    old = paired(db,"S022",rows)
    saved = dict(db.execute("select job,prediction from charges where job like 'S023-%' and status='ok'"))
    picks,preds = {},{}
    for j,row in enumerate(rows):
        d,i,h,y = row
        found = pool.select(h,trajectory(row,tags))
        picks[d,i] = {k:[v for _,v in found[k]] for k in "TA"}
        preds[d,i] = {k:saved[f"S023-{k}-{j:04}"] for k in "TA"}
        preds[d,i]["B"] = old[j][3]
    check(rows,preds,picks,"BTA",[58,56,67],[179,172])
    for k in "TA":
        detail(rows,preds,picks,k,"B")
        print("any coverage",stats([(d,y,preds[d,i][k],preds[d,i]["B"])
                           for d,i,h,y in rows if y in picks[d,i][k]]))


def check(rows,preds,picks,arms,expected,coverage):
    if [sum(preds[d,i][k]==y for d,i,h,y in rows) for k in arms]!=expected:
        raise ValueError("changed predictions")
    if [sum(y in picks[d,i][k] for d,i,h,y in rows) for k in arms if k!="B"]!=coverage:
        raise ValueError("changed examples")


def matched_control(db):
    from src.transfer_check import design
    rows = design()
    saved = dict(db.execute("SELECT job,prediction FROM charges WHERE job LIKE 'S020-%' AND status='ok'"))
    groups = defaultdict(list)
    for i,(d,y,_,bank) in enumerate(rows):
        choices = {k:[v for _,v in bank[k]] for k in "RMN"}
        if not choices["R"]==choices["M"]==choices["N"]:
            raise ValueError("unmatched labels")
        p = {k:saved[f"S020-{k}-{i:03}"] for k in "BRMNZ"}
        for k in "BMNZ":
            groups[k].append((d,y,p["R"],p[k]))
        tag = majority(choices["R"])
        if tag:
            for k in "RMNZ":
                groups["align"+k].append((d,tag,p[k],p["B"]))
    for key,group in groups.items():
        print("matched",key,stats(group))


def main():
    with closing(sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)) as db:
        matched_control(db)
        print("development")
        dev(db)
        print("fivefold")
        data,rows = train_rows()
        old,ctx = recognize(db,data,rows)
        table,tasks = planning(data,rows,old,ctx)
        preds = read_predictions(db,table,tasks,True)
        records,_ = select(data,rows,old,ctx)
        picks = {key:v[0] for key,v in records.items()}
        check(rows,preds,picks,"TSFD",[507,517,515,512],[1452,1423,1443,1446])
        random_control(data,rows)
        for k in "TSFD":
            detail(rows,preds,picks,k,"T" if k!="T" else "S")


if __name__=="__main__":
    main()
