"""S018 bounded batch experiment. Only the parent writes the ledger."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from statistics import median
from sys import argv
import http.client
import random
import json
import os
import sqlite3
import time

from src.context_probe import api, cases, messages, interval, NAMES, score
from src.api_audit import PRO
from src.strategy_pilot import Examples, price
from src.window_vectors import data

ARMS = "BLHPTFR"
WIDTH = 6


def prepare(k, h, full, groups):
    query = {"L": full[-1:], "H": full[-8:]}.get(k, h)
    m = messages(query)
    if k in ("F", "R", "M"):
        bank = groups["E4" if k == "F" else ("M" if k=="M" else "E5")]
        if len(bank) != 5:
            raise ValueError("example count")
        obj = json.loads(m[1]["content"])
        obj["examples"] = [{"history": x, "label": NAMES[y-1]} for x,y in bank]
        m[1]["content"] = json.dumps(obj, ensure_ascii=False)
    thought = k == "T"
    args = dict(model=PRO if k=="P" else api.MODEL, messages=m,
                thinking={"type":"enabled" if thought else "disabled"},
                stream=False, max_tokens=8192 if thought else 32)
    if not thought:
        args["temperature"] = 0
    return args


def matched(pool, retrieved, rng):
    used = {tuple(h) for h,_ in retrieved}
    result = []
    for _,label in retrieved:
        available = [x for x in pool[label] if tuple(x) not in used]
        chosen = rng.choice(available)
        used.add(tuple(chosen))
        result.append((chosen,label))
    return result


def batches(rows, arms):
    train = data()[0]
    bank = Examples([(h,y) for _,_,h,y in train])
    rng = random.Random(1801)
    pool = {label:[x for _,_,x,y in train if y==label] for label in range(1,9)}
    for start in range(0, len(rows), WIDTH):
        block = [(i,h,full,bank.groups(h)) for i,(_,_,h,full)
                 in enumerate(rows[start:start+WIDTH], start)]
        if "M" in arms:
            for _,_,_,g in block:
                g["M"] = matched(pool,g["E5"],rng)
        pos = (start//WIDTH) % len(arms)
        for k in arms[pos:] + arms[:pos]:
            yield {f"S018-{k}-{i:03}":prepare(k,h,full,g) for i,h,full,g in block}


def book(db, batch, width=WIDTH):
    if not 1 <= len(batch) <= width:
        raise ValueError("batch size")
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("select count(*) from charges where status='pending'").fetchone()[0]:
            raise RuntimeError("unsettled charges")
        todo = {job:v for job,v in batch.items()
                if not db.execute("select 1 from charges where job=?", (job,)).fetchone()}
        for job,v in todo.items():
            amount = price(v["model"],2**20,v["max_tokens"])
            db.execute("insert into charges(job,micro,status) values(?,?,'pending')",(job,amount))
        if api.CAP is not None and db.execute("select sum(micro) from charges").fetchone()[0] > api.CAP:
            raise RuntimeError("cap exceeded")
    return todo


def call(payload, key):
    conn = http.client.HTTPSConnection("api.deepseek.com",timeout=180)
    try:
        start = time.monotonic()
        conn.request("POST","/chat/completions",json.dumps(payload),
                     {"Authorization":"Bearer "+key,"Content-Type":"application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(response.status)
        reply = json.loads(response.read())
        ms = round(1000*(time.monotonic()-start))
        c = reply["choices"][0]
        raw = (c["message"].get("content") or "").strip()
        reasoning = bool(c["message"].pop("reasoning_content",None))
        c["message"]["content"] = str(NAMES.index(raw)+1) if raw in NAMES else ""
        return reply,ms,reasoning
    finally:
        conn.close()


def run(db,rows,arms,factory=batches, width=WIDTH):
    key = os.environ["DEEPSEEK_API_KEY"]
    if not key:
        raise RuntimeError("key missing")
    with ThreadPoolExecutor(width) as pool:
        for n,batch in enumerate(factory(rows,arms)):
            if date.today()!=date(2026,12,24):
                raise RuntimeError("check tariff")
            todo = book(db,batch,width)
            pending = {pool.submit(call,v,key):job for job,v in todo.items()}
            failures = []
            for future in as_completed(pending):
                job = pending[future]
                v = todo[job]
                try:
                    reply,ms,thinking = future.result()
                    finish = reply["choices"][0]["finish_reason"]
                    db.execute("insert into audit15 values(?,?,?,?)",(job,reply["model"],thinking,finish))
                    api.settle(db,job,reply,ms,v["model"],limit=v["max_tokens"])
                    if reply["model"]!=v["model"] or thinking!=(v["thinking"]["type"]=="enabled"):
                        failures.append((job,"model/mode"))
                except Exception as exc:
                    db.rollback()
                    failures.append((job,type(exc).__name__))
            if failures:
                raise RuntimeError(failures)
            if (n+1)%len(arms)==0:
                print("windows",min(len(rows),(n+1)//len(arms)*width),flush=True)


def report(db,rows):
    out = {}
    for k in ARMS+"M":
        v = db.execute("select prediction,micro,ms from charges where job like ? and status!='pending' order by job",
                       (f"S018-{k}-%",)).fetchall()
        if len(v)!=len(rows):
            continue
        out[k] = [r[0] for r in v]
        print(k,score([(r[1],p) for r,p in zip(rows,out[k])]),out[k].count(None),
              sum(r[1] for r in v),median(r[2] for r in v))
    for a,b in ["RF","RM","RB","FB","LB","HB","PB","TB"]:
        if a in out and b in out:
            pairs=[(r[0],r[1],p,q) for r,p,q in zip(rows,out[a],out[b])]
            print(a,b,interval(pairs),sum(p==y!=q for d,y,p,q in pairs),sum(q==y!=p for d,y,p,q in pairs))
    print(db.execute("select status,count(*),sum(micro) from charges group by status").fetchall())


if __name__=="__main__":
    db = sqlite3.connect(api.LEDGER.as_uri()+"?mode=rw",uri=True)
    rows = list(cases())
    if len(rows)!=61 or len(set(r[0] for r in rows))!=61:
        raise RuntimeError("sample mismatch")
    if argv[1:]==["--live"]:
        run(db,rows,ARMS)
    elif argv[1:]==["--matched"]:
        run(db,rows,"M")
    elif argv[1:]==["--dry"]:
        print("jobs",sum(len(b) for b in batches(rows,ARMS+"M")))
    report(db,rows)
