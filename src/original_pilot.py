"""S014 exact original ESConv message windows. No prompt logging."""
import json
import random
import sys
from collections import Counter, defaultdict
from src.cue_pilot import api, data, Examples, prompt, run_jobs
from src.cue_bootstrap import main as bootstrap
from src.window_vectors import read_split
from src.strategy_pilot import LABELS


def verify(row, case):
    _, stop, history, label = case
    d = row["dialog"]
    if (history != [(m["speaker"], m["content"]) for m in d[max(0,stop-4):stop]]
            or LABELS[label-1] != d[stop]["annotation"]["strategy"]):
        raise ValueError("source mismatch")


def exact(query, examples):
    messages = prompt(query, examples)
    body = json.loads(json.loads(json.dumps(messages))[1]["content"])
    expected = {"query": [list(pair) for pair in query], "examples": [
        {"history": [list(pair) for pair in h], "label": y} for h,y in examples]}
    if body != expected:
        raise ValueError("payload mismatch")
    return messages


def batches():
    a,b,_ = data()
    rows = list(read_split("D001"))
    random.Random(42).shuffle(rows)
    for r in a:
        verify(rows[r[0]],r)
    bank = Examples([(x,y) for _,_,x,y in a])
    for i,r in enumerate(random.Random(23).sample(b,100)):
        dialog,_,x,y = r
        verify(rows[1040+dialog],r)
        groups = bank.groups(x)
        order = list(groups)
        for k in order[i%3:]+order[:i%3]:
            yield f"S014-{i:03}-{k}", k, dialog, y, exact(x,groups[k])


def compare():
    from src.text_pilot import batches as previous
    db = api.sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)
    def pred(job):
        return db.execute("select prediction from charges where job=? and status in ('ok','invalid')",(job,)).fetchone()
    counts = defaultdict(Counter)
    for a,b in zip(batches(), previous(), strict=True):
        if a[0][4:] != b[0][4:] or a[1:4]!=b[1:4]:
            raise ValueError("not paired")
        c = counts[a[1],a[4]!=b[4]]
        c["n"] += 1
        p,q = pred(a[0]),pred(b[0])
        if p and q:
            c["paired"] += 1
            c["changed"] += int(p!=q)
            c["fixed"] += int(p[0]==a[3]!=q[0])
            c["lost"] += int(q[0]==a[3]!=p[0])
    for k,v in counts.items():
        print(k,dict(v))


if __name__ == "__main__":
    if sys.argv[1:] == ["--stats"]:
        bootstrap(batches)
    elif sys.argv[1:] == ["--compare"]:
        compare()
    else:
        run_jobs(sys.argv[1:] == ["--live-original"], list(batches()))
