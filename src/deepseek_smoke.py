"""Three synthetic calls only. No file, dataset or custom prompt input."""
import argparse
from datetime import date
import http.client
import json
import os
from pathlib import Path
import sqlite3
import time

from src.strategy_pilot import Examples, parse, price, prompt

MODEL = "deepseek-flash"
CAP = None  # No cumulative ceiling since 2026-12-24.
RESERVE = price(MODEL, 2**20, 32)
LEDGER = Path(__file__).resolve().parents[1]/"private"/"S007"/"charges.sqlite"
RATE_DATE = date(2026, 12, 23)


def fixtures():
    lines = ["I managed to finish my first drawing today.",
             "Is there a club directory at the library?",
             "Hello there!",
             "What should I pack for a short walk?",
             "My painting class was unusual.",
             "I feel uneasy about my first recital.",
             "The old studio moved and my bus route changed.",
             "Have you ever tried playing a musical instrument?"]
    bank = Examples([([("seeker", t)], i) for i, t in enumerate(lines, 1)])
    query = [("seeker", "My first piano recital is tomorrow and I feel nervous.")]
    return {name: prompt(query, examples) for name, examples in bank.groups(query).items()}


def reserve(db, group, model=MODEL, *, limit=32):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS charges
                   (job TEXT PRIMARY KEY, micro INTEGER NOT NULL CHECK(micro>=0),
                    status TEXT NOT NULL, tokens_in INTEGER, tokens_out INTEGER,
                    ms INTEGER, prediction INTEGER)""")
        spent, pending = db.execute(
            "SELECT coalesce(sum(micro),0), count(*) filter(where status='pending') FROM charges"
        ).fetchone()
        if pending or (CAP is not None and spent + price(model, 2**20, limit) > CAP):
            raise RuntimeError("unsettled request or budget risk: stop for review")
        if db.execute("SELECT 1 FROM charges WHERE job=?", (group,)).fetchone():
            return False
        db.execute("INSERT INTO charges(job,micro,status) VALUES(?,?,'pending')",
                   (group, price(model, 2**20, limit)))
    return True


def settle(db, group, reply, ms, model=MODEL, *, limit=32):
    u = reply["usage"]
    x, y = u["prompt_tokens"], u["completion_tokens"]
    cost = price(model, x, y)
    if x < 1 or x > 2**20 or y > limit or u["total_tokens"] != x+y:
        raise ValueError("unexpected token accounting")
    choice, = reply["choices"]
    pred = parse(choice["message"]["content"]) if choice["finish_reason"] == "stop" else None
    with db:
        cur = db.execute("""UPDATE charges SET micro=?,status=?,tokens_in=?,tokens_out=?,
                         ms=?,prediction=? WHERE job=? AND status='pending'""",
                         (cost, "ok" if pred else "invalid", x, y, ms, pred, group))
        if cur.rowcount != 1:
            raise RuntimeError("reservation missing")


def send(group, key):
    body = json.dumps(dict(model=MODEL, messages=fixtures()[group],
                           thinking={"type": "disabled"}, max_tokens=32,
                           temperature=0, stream=False))
    client = http.client.HTTPSConnection("api.deepseek.com", timeout=45)
    try:
        client.request("POST", "/chat/completions", body,
                       {"Authorization": "Bearer "+key, "Content-Type": "application/json"})
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError("HTTP error")
        return json.loads(response.read(65536))
    finally:
        client.close()


def run(db, key):
    for group in fixtures():
        if date.today() != RATE_DATE:
            raise RuntimeError("recheck model and tariff before paid calls")
        if not reserve(db, group):
            continue
        started = time.monotonic()
        try:
            reply = send(group, key)
            settle(db, group, reply, round((time.monotonic()-started)*1000))
        except Exception:
            raise RuntimeError("unsettled call; check provider bill before resuming") from None
    return db.execute("SELECT job,status,micro,tokens_in,tokens_out,ms FROM charges").fetchall()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-synthetic", action="store_true")
    args = parser.parse_args()
    if not args.live_synthetic:
        print("offline", list(fixtures()), "reserved CNY per call", RESERVE/1e6)
        return
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise SystemExit("DEEPSEEK_API_KEY missing")
    LEDGER.parent.mkdir(exist_ok=True, parents=True)
    with sqlite3.connect(LEDGER) as db:
        print(run(db, key))


if __name__ == "__main__":
    main()
