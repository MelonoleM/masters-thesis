"""S026 contextual recognition. Keep S024 system instructions and output contract."""
from contextlib import closing
import json
import sqlite3

from src.group_cv import WIDTH, api, history, inputs, run, train_rows
from src.history_tags import request


def contexts(data, rows):
    for (d,i),text in inputs(rows):
        dialog = data[d]["dialog"]
        msg = dialog[i]
        if (msg["speaker"],msg["content"]) != ("supporter", text):
            raise ValueError("wrong focus")
        if i:
            preceding = [(m["speaker"],m["content"]) for m in dialog[max(0,i-4):i]]
            yield (d,i), preceding, text


def job(arm, key):
    return "S026-%s-%04d-%03d" % (arm,*key)


def payload(preceding, text):
    if not 1 <= len(preceding) <= 4:
        raise ValueError("history length")
    p = request(text)
    p["messages"][1]["content"] = json.dumps(
        {"preceding_dialogue":preceding,"supporter_message":text},ensure_ascii=False)
    return p


def batches(items,arms):
    for start in range(0,len(items),WIDTH):
        yield {job("H",k):payload(h,s) for k,h,s in items[start:start+WIDTH]}


def saved(db,arm,keys):
    data = dict(db.execute("SELECT job,prediction FROM charges WHERE job LIKE ? AND status!='pending'",
                           ("S026-"+arm+"-%",)))
    if set(data)!={job(arm,k) for k in keys}:
        raise ValueError(f"incomplete {arm}: {len(data)}")
    return {k:data[job(arm,k)] for k in keys}


def recognize(db,data,rows,live=False):
    old = history(db,rows,False)
    items = list(contexts(data,rows))
    if len(items)!=4287 or len(old)!=4398:
        raise ValueError("unexpected history count")
    if live:
        run(db,items,"H",factory=batches,width=WIDTH)
    new = saved(db,"H",[k for k,h,s in items])
    print("new recognition",len(new),"invalid",sum(v is None for v in new.values()),flush=True)
    return old, old | new


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    args = parser.parse_args()
    uri = api.LEDGER.as_uri()+("?mode=rw" if args.live else "?mode=ro")
    with closing(sqlite3.connect(uri,uri=True)) as db:
        recognize(db,*train_rows(),live=args.live)
