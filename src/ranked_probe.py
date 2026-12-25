"""S040. No remote calls without --live."""
import http.client
import json
import os
import random
import re
import sqlite3
import sys
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from time import monotonic

from src.dev_census import split
from src.paired_baselines import api, book, matched
from src.strategy_pilot import Examples, prompt, price, LABELS

ARMS = "BRMD"
PREFIX = "S040J" if "--json" in sys.argv else "S040"


def decode(raw):
    try:
        labels = json.loads(raw)["ranked"]
    except (ValueError, KeyError, TypeError):
        return "", "schema"
    if not isinstance(labels,list) or len(labels)!=3:
        return "", "length"
    if any(x not in LABELS for x in labels):
        return "", "unknown"
    if len(set(labels))!=3:
        return "", "duplicate"
    return "".join(str(LABELS.index(x)+1) for x in labels), "ok"


def structured(payload):
    system,user = payload["messages"]
    system["content"] = system["content"].rsplit("\n",1)[0] + (
        "\nExamples each show only ONE observed label. For the query, give THREE distinct "
        "strategy names in decreasing likelihood of being observed. Copy names exactly "
        "from this list: " + json.dumps(LABELS) +
        '\nOutput only a JSON object of the form {"ranked":["first name","second name","third name"]}.')
    data = json.loads(user["content"])
    for ex in data["examples"]:
        ex["observed_strategy"] = LABELS[ex.pop("label")-1]
    user["content"] = json.dumps(data,ensure_ascii=False)
    payload.update(max_tokens=128,response_format={"type":"json_object"})
    return payload


def parse(raw):
    s = raw.strip()
    return s if re.fullmatch("[1-8]{3}", s) and len(set(s)) == 3 else ""


def sample():
    train, _, dev, _ = split()
    groups = defaultdict(list)
    for d, _, h, y in dev:
        groups[d].append((h, y))
    rng = random.Random(40)
    rows = [rng.choice(groups[d]) for d in sorted(groups)]
    if len(rows) != 130:
        raise ValueError("coverage")
    return [(h,y) for _,_,h,y in train], rows


def jobs(train, rows):
    rng = random.Random(4001)
    bank = Examples(train)
    pool = defaultdict(list)
    indices = defaultdict(set)
    for i,(h,y) in enumerate(train):
        pool[y].append(h)
        indices[y].add(i)
    for i,(q,_) in enumerate(rows):
        r = bank.groups(q)["E5"]
        diverse, skip = [], set()
        while len(diverse) < 5:
            x,y = bank.groups(q, excluded=skip)["E5"][0]
            diverse.append((x,y))
            skip.update(indices[y])
        groups = dict(B=[], R=r, M=matched(pool,r,rng), D=diverse)
        for a in ARMS[i%4:] + ARMS[:i%4]:
            m = prompt(q, groups[a])
            m[0]["content"] = m[0]["content"].rsplit("\n",1)[0] + (
                "\nRank the three most likely strategies, most likely first. "
                "Return exactly three distinct digits from 1 to 8 without spaces or explanation.")
            yield f"S040-{a}-{i:03}", dict(messages=m, model=api.MODEL,
                thinking={"type":"disabled"}, temperature=0, max_tokens=32, stream=False)


def request(payload, key):
    conn = http.client.HTTPSConnection("api.deepseek.com", timeout=120)
    try:
        start = monotonic()
        conn.request("POST","/chat/completions",json.dumps(payload),
                     {"Authorization":"Bearer "+key,"Content-Type":"application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(response.status)
        reply = json.loads(response.read())
        choice, = reply["choices"]
        msg = choice["message"]
        u = reply["usage"]
        x,y = u["prompt_tokens"],u["completion_tokens"]
        if (reply["model"] != api.MODEL or msg.get("reasoning_content") or
                not 0 < x <= 2**20 or not 0 <= y <= payload["max_tokens"] or u["total_tokens"] != x+y):
            raise ValueError("model or usage")
        rank = parse(msg.get("content") or "") if choice["finish_reason"]=="stop" else ""
        status = "ok" if rank else "invalid"
        if "response_format" in payload:
            rank,status = decode(msg.get("content")) if choice["finish_reason"]=="stop" else ("","finish")
        return (price(api.MODEL,x,y),status,x,y,
                round((monotonic()-start)*1000),int(rank) if rank else None)
    finally:
        conn.close()


def run(db, tasks):
    key = os.environ["DEEPSEEK_API_KEY"]
    if not key or api.MODEL != "deepseek-flash":
        raise ValueError("config")
    with ThreadPoolExecutor(12) as pool:
        for start in range(0,len(tasks),12):
            if date.today()!=date(2026,12,25):
                raise ValueError("recheck tariff")
            todo = book(db,dict(tasks[start:start+12]),12)
            batch = {pool.submit(request,v,key):k for k,v in todo.items()}
            failures = []
            for f in as_completed(batch):
                if f.exception():
                    failures.append((batch[f],str(f.exception()) if type(f.exception())==RuntimeError
                                     else type(f.exception()).__name__))
                    continue
                with db:
                    db.execute("""UPDATE charges SET micro=?,status=?,tokens_in=?,tokens_out=?,
                        ms=?,prediction=? WHERE job=? AND status='pending'""", (*f.result(),batch[f]))
            if failures:
                raise RuntimeError(failures)
            if start%120==0:
                print("checked",start+len(batch),flush=True)


def report(db, rows):
    data = db.execute("select job,prediction,micro from charges where job like ? and status!='pending'",(PREFIX+"-%",)).fetchall()
    print(db.execute("select status,count(*) from charges where job like ? group by status",(PREFIX+"-%",)).fetchall())
    print("completed",len(data),"micro",sum(x[2] for x in data))
    if len(data)!=4*len(rows):
        return
    ranks = {k:str(p or "") for k,p,_ in data}
    hit = {}
    for a in ARMS:
        rr = [ranks[f"{PREFIX}-{a}-{i:03}"] for i in range(len(rows))]
        pos = [r.find(str(y))+1 for r,(_,y) in zip(rr,rows)]
        hit[a] = {i for i,p in enumerate(pos) if p}
        print(a,"invalid",rr.count(""),"top1",pos.count(1),"top3",len(hit[a]),
              "mrr",round(sum(1/p for p in pos if p)/len(rows),4),
              "rare",sum(rows[i][1] in (2,6,7,8) for i in hit[a]),
              "frequency",sorted(Counter("".join(rr)).items()))
    for a,b in ("RB","RM","DR","DB"):
        print(a,b,"gain loss",len(hit[a]-hit[b]),len(hit[b]-hit[a]))


if __name__=="__main__":
    train,rows = sample()
    print("labels",Counter(y for _,y in rows))
    db = sqlite3.connect(api.LEDGER.as_uri()+"?mode=rw",uri=True)
    z = [y for y,n in Counter(y for _,y in train).most_common(3)]
    print("fixed",z,Counter(y for _,y in rows if y in z),sum(1/(1+z.index(y)) for _,y in rows if y in z)/len(rows))
    args = [s for s in sys.argv[1:] if s!="--json"]
    if args in (["--dry"],["--live"]):
        tasks = list(jobs(train,rows))
        if PREFIX=="S040J":
            tasks = [(k.replace("S040-", "S040J-"),structured(v)) for k,v in tasks]
        print("jobs",len(tasks),flush=True)
        if args==["--live"]:
            run(db,tasks)
    report(db,rows)
