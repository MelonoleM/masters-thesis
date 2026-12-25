"""S028. Frozen S027 retrieval, final predictions from DeepSeek only."""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
import sqlite3

from src.contextual_tags import recognize, job as context_job
from src.group_cv import api, describe, parts, train_rows, job as original_job
from src.history_tags import history_keys
from src.paired_baselines import prepare, run
from src.soft_cv import Calibration, contrast, rank, training_keys
from src.strategy_suffix import Pool, labels, vote, words

WIDTH = 40
METHODS = "SFD"


def payload(h, examples):
    return prepare("R",h,h,{"E5":examples})


def assign(key, h, picks):
    """Reuse only equal serialized payloads at this exact dialogue position."""
    known, mapping, tasks = {}, {}, {}
    for k in "TPH"+METHODS:
        body = payload(h,picks[k])
        signature = json.dumps(body,ensure_ascii=False,sort_keys=True)
        if k=="T":
            name = original_job("T",key)
        elif k=="P":
            name = original_job("A",key)
        elif signature in known:
            name = known[signature]
        elif k=="H":
            name = context_job("A",key)
        else:
            digest = hashlib.sha256(signature.encode()).hexdigest()[:20]
            name = "S028-%s-%04d-%03d-%s"%(k,*key,digest)
            tasks[name] = body
        mapping[k] = name
        known.setdefault(signature,name)
    return mapping,tasks


def planning(data,rows,old,ctx):
    ref = labels(data)
    table,tasks = {},{}
    hits = Counter()
    for fold,train,valid in parts(data,rows):
        bank = Pool(train)
        if len(train)!=832 or len(bank.docs)+len(valid)!=2476:
            raise ValueError("fold size")
        cal = Calibration(training_keys(old,fold),old,ctx,ref)
        for d,i,h,y in valid:
            keys = history_keys((d,i,h,None))
            if any(j!=d or t>=i or t<i-4 for j,t in keys):
                raise ValueError("history")
            p = tuple(old[k] for k in keys)
            c = tuple(ctx[k] for k in keys)
            distributions = [cal.distribution(x,z) for x,z in zip(p,c)]
            ids,_ = rank(bank,h,p,c,distributions)
            q = words(h)
            picks = {k:[bank.docs[j] for j in ids[k]] for k in "TPH"+METHODS}
            for k,examples in picks.items():
                if len(examples)!=5 or any(words(x)==q for x,v in examples):
                    raise ValueError("bad neighbor")
                hits[k] += int(vote([v for x,v in examples])==y)
            mapping,new = assign((d,i),h,picks)
            table[d,i] = mapping
            tasks.update(new)
        print("fold",fold+1,len(valid),"planned so far",len(tasks),flush=True)
    if len(table)!=2476 or [hits[k] for k in "TPHSFD"]!=[573,586,579,572,581,591]:
        raise ValueError("S027 mismatch")
    return table,tasks


def read_predictions(db,table,tasks,complete):
    saved = dict(db.execute("""SELECT job,prediction FROM charges
                 WHERE status!='pending' AND (job LIKE 'S024-%' OR job LIKE 'S026-%' OR job LIKE 'S028-%')"""))
    used = {name for mapping in table.values() for name in mapping.values()}
    old = {name for name in used if not name.startswith("S028-")}
    if not old.issubset(saved) or used-old!=set(tasks):
        raise ValueError("missing control data")
    if {j for j in saved if j.startswith("S028-")}-set(tasks):
        raise ValueError("experiment changed")
    if complete and used-set(saved):
        raise ValueError(f"incomplete: {len(used-set(saved))} requests missing")
    return {key:{k:saved[name] for k,name in m.items() if name in saved} for key,m in table.items()}


def batches(tasks,arms):
    names = list(tasks)
    for i in range(0,len(names),WIDTH):
        yield {j:tasks[j] for j in names[i:i+WIDTH]}


def report(data,rows,preds):
    for f,_,valid in parts(data,rows):
        print("fold",f+1,len(valid),[describe(valid,preds,k)[0] for k in "TPHSFD"])
    for k in "TPHSFD":
        print(k,describe(rows,preds,k),"invalid",sum(v[k] is None for v in preds.values()))
    for a,b in ("ST","FT","DT","SH","FH","DH","DF","FS"):
        print(a,b,contrast(rows,preds,a,b),flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",nargs="?",default="report",choices=["report","dry","live"])
    args = parser.parse_args()
    data,rows = train_rows()
    uri = api.LEDGER.as_uri()+("?mode=rw" if args.mode=="live" else "?mode=ro")
    with closing(sqlite3.connect(uri,uri=True)) as db:
        old,ctx = recognize(db,data,rows)
        table,tasks = planning(data,rows,old,ctx)
        for k in METHODS:
            print("source",k,Counter(m[k][:6] for m in table.values()))
        print("unique",len(tasks),"digest",hashlib.sha256("".join(tasks).encode()).hexdigest(),flush=True)
        base = read_predictions(db,table,tasks,False)
        if [describe(rows,base,k)[0] for k in "TPH"]!=[507,508,514]:
            raise ValueError("control results")
        if args.mode=="dry":
            return
        if args.mode=="live":
            if len(tasks)!=2986 or hashlib.sha256("".join(tasks).encode()).hexdigest()!="fe55b74b6684b7b54d9856b0f48ed1ba5e33bf1f023a03bb724218bd93100c37":
                raise ValueError("requests changed")
            run(db,tasks,"X",factory=batches,width=WIDTH)
        preds = read_predictions(db,table,tasks,True)
        report(data,rows,preds)
        print(db.execute("select status,count(*),sum(micro) from charges where job like 'S028-%' group by status").fetchall())


if __name__=="__main__":
    main()
