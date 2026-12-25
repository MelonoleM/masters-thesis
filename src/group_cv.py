"""S024. Dialogue-grouped fivefold retrieval, training partition only."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
from pathlib import Path
from random import Random
import sqlite3
from statistics import mean

from src.history_tags import inputs, request
from src.strategy_suffix import Pool, trajectory, vote, labels
from src.unified_dev import api, positions, read_split, run, words
from src.paired_baselines import prepare, score, interval

WIDTH = 64
N = 2476
H = 4398


def train_rows():
    sha = hashlib.sha256(Path("data/raw/ESConv-20261218.json").read_bytes()).hexdigest()
    if sha != "aa0556c5b330562ba009c1cd5137486bfa2a7255f33225a6524cd58f7efdd9af":
        raise ValueError("changed dataset")
    data = list(read_split("D001"))
    Random(42).shuffle(data)
    data = data[:1040]
    rows = [r for r in positions(data) if r[2][-1][0]=="supporter"]
    if len(rows)!=N or len(inputs(rows))!=H or len(data)!=1040:
        raise ValueError("split mismatch")
    if len({tuple((m["speaker"],m["content"]) for m in d["dialog"]) for d in data})!=1040:
        raise ValueError("duplicate dialogues")
    return data, rows


def parts(data, rows):
    covered = set()
    for fold in range(5):
        train = [d for j,d in enumerate(data) if j%5 != fold]
        valid = [r for r in rows if r[0]%5 == fold]
        keys = {(d,i) for d,i,_,_ in valid}
        if len(keys)!=len(valid) or covered & keys:
            raise ValueError("duplicate prediction position")
        covered.update(keys)
        yield fold, train, valid
    if len(covered)!=len(rows):
        raise ValueError("incomplete coverage")


def job(k, key):
    return "S024-%s-%04d-%03d" % (k,*key)


def history_batches(items,arms):
    for start in range(0,len(items),WIDTH):
        yield {job("H",key):request(text) for key,text in items[start:start+WIDTH]}


def results(db, arm, keys):
    saved = dict(db.execute("select job,prediction from charges where job like ? and status!='pending'",
                            ("S024-"+arm+"-%",)))
    if set(saved) != {job(arm,k) for k in keys}:
        raise ValueError(f"incomplete {arm}: {len(saved)}")
    return {k:saved[job(arm,k)] for k in keys}


def history(db,rows,live):
    items = inputs(rows)
    if live:
        run(db,items,"H",factory=history_batches,width=WIDTH)
    tags = results(db,"H",[key for key,_ in items])
    print("recognized",len(tags),sum(t is not None for t in tags.values()),flush=True)
    return tags


def select_cases(data,rows,tags):
    items = []
    for f,train,valid in parts(data,rows):
        pool = Pool(train)
        if len(train)!=832 or len(pool.docs)+len(valid)!=N:
            raise ValueError("fold size")
        for row in valid:
            d,i,h,_ = row
            path = trajectory(row,tags)
            picks = pool.select(h,path)
            q = words(h)
            for examples in picks.values():
                if len(examples)!=5 or any(words(x)==q for x,_ in examples):
                    raise ValueError("invalid cases")
            items.append(((d,i),h,picks,pool.major,pool.next.get(path[-1],pool.major)))
    return items


def paired_batches(items,arms):
    if arms!="TA":
        raise ValueError("protocol")
    for start in range(0,len(items),WIDTH):
        for k in (arms if start//WIDTH%2==0 else arms[::-1]):
            yield {job(k,key):prepare("R",h,h,{"E5":picks[k]})
                   for key,h,picks,_,_ in items[start:start+WIDTH]}


def votes(items):
    preds = {}
    for key,_,picks,major,transition in items:
        entry = {"major":major,"trans":transition}
        for arm in "TLA":
            ys = [y for _,y in picks[arm]]
            entry["vote"+arm] = vote(ys)
            entry["first"+arm] = Counter(ys).most_common(1)[0][0]
        preds[key] = entry
    return preds


def attach(db,preds):
    for arm in "TA":
        values = results(db,arm,list(preds))
        for key,value in values.items():
            preds[key][arm] = value


def describe(rows,preds,arm):
    by_dialog = defaultdict(list)
    pairs = []
    for d,i,_,y in rows:
        x = preds[d,i][arm]
        pairs.append((y,x))
        by_dialog[d].append(x==y)
    acc,f1 = score(pairs)
    return (sum(y==x for y,x in pairs),round(100*acc,3),round(100*f1,3),
            round(mean(mean(v) for v in by_dialog.values())*100,3))


def comparison(rows,preds,a,b):
    pairs = [(d,y,preds[d,i][a],preds[d,i][b]) for d,i,_,y in rows]
    gain = sum(y==x!=z for _,y,x,z in pairs)
    loss = sum(y==z!=x for _,y,x,z in pairs)
    low,high = interval(pairs)
    return (gain,loss,round(100*(gain-loss)/len(rows),3),round(100*low,3),round(100*high,3))


def report(data,rows,tags,preds):
    if len(preds)!=len(rows) or set(preds)!={(d,i) for d,i,h,y in rows}:
        raise ValueError("coverage")
    gold = labels(data)
    print("tag accuracy",sum(t==gold[key] for key,t in tags.items()),len(tags))
    print("correct/accuracy/macro/equal")
    for f,train,valid in parts(data,rows):
        print(f+1,len(valid),len({r[0] for r in valid}),
              {k:describe(valid,preds,k) for k in ("T","A","voteT","voteA","voteL","firstT","firstA","trans","major")
               if k in next(iter(preds.values()))})
    for k in next(iter(preds.values())):
        print("all",k,describe(rows,preds,k))
    for a,b in (("voteA","voteT"),("voteA","voteL"),("firstA","firstT"),
                ("trans","major"),("A","T")):
        if a in next(iter(preds.values())):
            print("contrast",a,b,comparison(rows,preds,a,b))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",nargs="?",default="report",
                        choices=["history","dry","predict","report","votes"])
    args = parser.parse_args()
    data,rows = train_rows()
    live = args.mode in ("history","predict")
    uri = api.LEDGER.as_uri()+("?mode=rw" if live else "?mode=ro")
    with closing(sqlite3.connect(uri,uri=True)) as db:
        tags = history(db,rows,args.mode=="history")
        if args.mode=="history":
            return
        items = select_cases(data,rows,tags)
        preds = votes(items)
        if args.mode=="dry":
            jobs = [jobid for batch in paired_batches(items,"TA") for jobid in batch]
            if len(jobs)!=2*N or len(set(jobs))!=2*N:
                raise ValueError("unexpected job count")
            print("planned",len(jobs),flush=True)
            return
        if args.mode=="predict":
            run(db,items,"TA",factory=paired_batches,width=WIDTH)
        if args.mode!="votes":
            attach(db,preds)
        report(data,rows,tags,preds)
        print(db.execute("select substr(job,6,1),status,count(*),sum(micro) from charges where job like 'S024-%' group by 1,2").fetchall())


if __name__=="__main__":
    main()
