"""S023: same candidate pool for BM25 and observed strategy suffix matching."""
from collections import Counter, defaultdict
from contextlib import closing
from random import Random
import argparse
import math
import sqlite3

from src.unified_dev import api, groups, paired, positions, read_split, words, LABELS, run, BLOCK
from src.history_tags import history_keys, load
from src.paired_baselines import prepare, interval, score, Examples


def suffix(a, b):
    n = 0
    for x, y in zip(reversed(a),reversed(b)):
        if x is None or x != y:
            break
        n += 1
    return n


def vote(labels):
    counts = Counter(labels)
    return min(counts, key=lambda y: (-counts[y],y))


def labels(dialogs):
    return {(j,i): LABELS.index(m["annotation"]["strategy"])+1
            for j,row in enumerate(dialogs) for i,m in enumerate(row["dialog"])
            if m["speaker"] == "supporter"}


def trajectory(row, tags):
    return tuple(tags[k] for k in history_keys(row))


class Pool:
    def __init__(self, train):
        rows = [r for r in positions(train) if r[2][-1][0] == "supporter"]
        tags = labels(train)
        self.docs = [(r[2],r[3]) for r in rows]
        self.paths = [trajectory(r,tags) for r in rows]
        self.keys = [words(h) for h,y in self.docs]
        self.index = Examples(self.docs).index
        self.major = vote([y for h,y in self.docs])
        table = defaultdict(list)
        for p,(_,y) in zip(self.paths,self.docs):
            table[p[-1]].append(y)
        self.next = {x:vote(ys) for x,ys in table.items()}
        self.counts = {x:Counter(ys) for x,ys in table.items()}

    def select(self, h, path):
        q = words(h)
        scores = [0.0]*len(self.docs)
        for word in dict.fromkeys(q):
            posts = self.index.get(word,())
            idf = math.log((len(scores)+1)/(len(posts)+.5))
            for i,f in posts:
                scores[i] += idf*f
        order = sorted((i for i,k in enumerate(self.keys) if k!=q),
                       key=scores.__getitem__,reverse=True)
        lengths = {i:suffix(path,self.paths[i]) for i in order}
        picks = {"T":order[:5],
                 "L":sorted(order,key=lambda i:lengths[i]>0,reverse=True)[:5],
                 "A":sorted(order,key=lengths.get,reverse=True)[:5]}
        return {k:[self.docs[i] for i in v] for k,v in picks.items()}


def batches(items,arms):
    for start in range(0,len(items),BLOCK):
        for k in (arms if start//BLOCK%2==0 else arms[::-1]):
            yield {f"S023-{k}-{i:04}":prepare("R",h,h,{"E5":picks[k]})
                   for i,(h,picks) in enumerate(items[start:start+BLOCK],start)}


def compare(rows, preds, a,b):
    pairs = [(d,y,x,z) for (d,_,_,y),x,z in zip(rows,preds[a],preds[b],strict=True)]
    print(a,b,"gain/loss",sum(x==y!=z for _,y,x,z in pairs),
          sum(z==y!=x for _,y,x,z in pairs),"CI",interval(pairs))


def diagnostics(rows,items,prev,preds):
    """Post hoc, label agreement only. No direct case relevance judgments."""
    for key in "TLA":
        ranks = [next((i for i,(_,y) in enumerate(s[key],1) if y==r[3]),0)
                 for r,(_,s) in zip(rows,items)]
        print(key,"first/any/MRR",ranks.count(1),sum(bool(i) for i in ranks),
              sum(1/i for i in ranks if i)/len(rows))
    for k in "TL":
        for n in (1,5):
            def hit(p,arm,y):
                return y in [z for _,z in p[arm][:n]]
            print("A vs",k,n,interval([(d,True,hit(p,"A",y),hit(p,k,y))
                                       for (_,p),(d,_,_,y) in zip(items,rows)]))
    for k in ("B","R","T","A"):
        if k not in preds:
            continue
        paired_rows = [(d,True,x==z,y==z)
                       for (d,_,_,y),x,z in zip(rows,preds[k],prev)]
        print(k,"repeat gap",interval(paired_rows))
        print(k,"by prev (class, n, actual, predicted)",
              [(v,prev.count(v),sum(t==v==r[3] for t,r in zip(prev,rows)),
                sum(t==v==x for t,x in zip(prev,preds[k]))) for v in range(1,9)])


def evaluate(db, live=False, dry=False):
    rows = groups()[1]
    data = list(read_split("D001"))
    Random(42).shuffle(data)
    pool = Pool(data[:1040])
    if len(pool.docs)!=2476:
        raise ValueError("pool size")
    print("train",pool.major,pool.next,sorted((k,sum(v.values()),v[k],v[pool.next[k]]) for k,v in pool.counts.items()))
    tags = load(db,rows)
    paths = [trajectory(r,tags) for r in rows]
    items = [(r[2],pool.select(r[2],p)) for r,p in zip(rows,paths)]
    print("lengths",Counter(map(len,paths)), "T/L and L/A different",
          *[sum(s[x]!=s[y] for h,s in items) for x,y in ("TL","LA")])
    if dry:
        jobs = [k for batch in batches(items,"TA") for k in batch]
        if len(set(jobs))!=594 or len(jobs)!=594:
            raise ValueError("job count")
        print("planned",len(jobs))
        return
    if live:
        run(db,items,"TA",factory=batches,width=BLOCK)
    old = paired(db,"S022",rows)
    preds = {"B":[v[3] for v in old],"R":[v[2] for v in old],
             "major":[pool.major]*len(rows),"repeat":[p[-1] for p in paths],
             "trans":[pool.next.get(p[-1],pool.major) for p in paths]}
    for k in "TLA":
        preds["vote"+k] = [vote([y for _,y in s[k]]) for _,s in items]
    for k in "TA":
        actual = dict(db.execute("SELECT job,prediction FROM charges WHERE job LIKE ? AND status!='pending'",
                                 (f"S023-{k}-%",)))
        if len(actual)==len(rows):
            preds[k] = [actual[f"S023-{k}-{j:04}"] for j in range(len(rows))]
    gold = labels(data[1040:1170])
    prev = [gold[d,i-1] for d,i,h,y in rows]
    ys = [r[3] for r in rows]
    print("recognition",sum(v==gold[q] for q,v in tags.items()),len(tags),
          "prev",sum(x==z for x,z in zip(preds["repeat"],prev)))
    print("actual repeats",sum(y==z for y,z in zip(ys,prev)))
    print("previous annotated label diagnostic",sum(pool.next[z]==y for y,z in zip(ys,prev)))
    for k,v in preds.items():
        print(k,score(list(zip(ys,v))),"correct",sum(x==y for x,y in zip(v,ys)),
              "repeat",sum(x==z for x,z in zip(v,prev)),
              "wrong-repeat",sum(x==z!=y for x,z,y in zip(v,prev,ys)),
              "switch-hit",sum(x==y!=z for x,z,y in zip(v,prev,ys)))
    diagnostics(rows,items,prev,preds)
    for a,b in [("trans","B"),("trans","major"),("trans","repeat"),("voteA","voteT"),
                ("voteA","voteL"),("A","T"),("T","B"),("A","B")]:
        if a in preds and b in preds:
            compare(rows,preds,a,b)
    print(db.execute("select substr(job,6,1),status,count(*),sum(micro) from charges where job like 'S023-%' group by 1,2").fetchall())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live",action="store_true")
    mode.add_argument("--dry",action="store_true")
    args = parser.parse_args()
    uri = api.LEDGER.as_uri()+("?mode=rw" if args.live else "?mode=ro")
    with closing(sqlite3.connect(uri,uri=True)) as db:
        evaluate(db,args.live,args.dry)
