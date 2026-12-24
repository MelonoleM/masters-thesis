"""S011. Only fixed invented cases. Never reads a dialogue file."""
import argparse
from datetime import date
import http.client
import json
import os
import random
import sqlite3
from contextlib import closing
import time

from src.deepseek_smoke import LEDGER, RATE_DATE, reserve, settle
from src.strategy_pilot import Examples, prompt

FLASH, PRO = "deepseek-flash", "deepseek-v4-pro"
GROUPS = {"E3": (FLASH, "E3"), "E4": (FLASH, "E4"), "E5": (FLASH, "E5"),
          "E6": (PRO, "E3"), "E7": (PRO, "E5"), "E8": (PRO, "E4")}
BANK = [
    "I made a small clay pot. Does that count as progress?",
    "Is a lending library free to join?",
    "Hello and thanks for meeting me.",
    "How could I get started on my essay?",
    "Something happened during practice.",
    "I am so disappointed about the rain.",
    "I had to change trains twice when they moved my stop. Are you following?",
    "Have you ever taken a dance lesson yourself?",
    "I finally sent my poem in despite being scared.",
    "What is a community garden?",
    "That is all for today. Goodbye!",
    "Any practical tips for learning a new song?",
    "There is more to the story but I do not know where to begin.",
    "I am excited and anxious at the same time.",
    "Can you sum up what I told you about the schedule?",
    "Tell me about a time you tried something unfamiliar."
]
# Shared last turn, then two independent contexts, hidden targets and continuations.
PAIRS = [
    ("So I went back to the pool.",
     ("I was afraid of swimming for years. Today I finally tried again.", 1, "That took real courage."),
     ("The swim coach said something strange and I have not told you what.", 5, "What did the coach say?")),
    ("I keep thinking about the audition.",
     ("I feel both proud and embarrassed and I want someone to understand.", 6, "You sound torn between pride and embarrassment."),
     ("I need one practical way to rehearse tomorrow.", 4, "Try a short rehearsal with a timer.")),
    ("That is why I mentioned the book club.",
     ("I wonder what the term rotating host means.", 2, "It means members take turns hosting."),
     ("I would love to hear how your first club meeting went.", 8, "I spent my first meeting listening.")),
    ("That is all I have to say.",
     ("Thanks for listening. I need to go now.", 3, "Bye, take care."),
     ("My bus is late and the shop closes early. Could you recap the problem?", 7, "The delay might make you miss closing time.")),
    ("I start at the bakery tomorrow.",
     ("Could you share a memory of your first day at a job?", 8, "I once showed up an hour early on my first day."),
     ("What exactly does a trial shift mean?", 2, "It is a short work period used to assess fit.")),
    ("The concert is on Friday.",
     ("The room changed, then the time moved. Can you tell me what you understood?", 7, "Both the venue and the start time changed."),
     ("I would like a suggestion for reminding the audience of the changes.", 4, "Send one update with the new details.")),
    ("I finished the mural.",
     ("I need to hear that all those hours were worth something.", 1, "Your persistence is worth celebrating."),
     ("I expected joy but I feel strangely empty.", 6, "Finishing has left you feeling quite hollow.")),
    ("Here I am again.",
     ("Hello, just stopping by to say hi before I head out.", 3, "Hi, nice to see you!"),
     ("There is one detail about my class that I want you to ask me about.", 5, "What happened in class?"))
]


def jobs():
    bank = Examples([([("seeker", s)], 1+i % 8) for i, s in enumerate(BANK)])
    work = {}
    for p, (last, *cases) in enumerate(PAIRS):
        for k, (first, target, _) in enumerate(cases):
            x = [("seeker", first), ("supporter", "I am listening."), ("seeker", last)]
            examples = bank.groups(x)
            for name, (model, mode) in GROUPS.items():
                job = f"S011-{name}-{2*p+k:02}"
                work[job] = (model, prompt(x, examples[mode]), target)
    return work


def send(job, key):
    model, messages, _ = jobs()[job]
    body = json.dumps(dict(model=model, messages=messages, thinking={"type": "disabled"},
                           temperature=0, max_tokens=32, stream=False))
    client = http.client.HTTPSConnection("api.deepseek.com", timeout=45)
    try:
        client.request("POST", "/chat/completions", body,
                       {"Authorization": "Bearer "+key, "Content-Type": "application/json"})
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError("provider error")
        return json.loads(response.read(65536))
    finally:
        client.close()


def run(db, key):
    work = jobs()
    order = list(work)
    random.Random(23).shuffle(order)
    for job in order:
        model = work[job][0]
        if date.today() != RATE_DATE:
            raise RuntimeError("check rates")
        if not reserve(db, job, model):
            continue
        started = time.monotonic()
        try:
            reply = send(job, key)
            settle(db, job, reply, round((time.monotonic()-started)*1000), model)
        except Exception:
            raise RuntimeError("unsettled, stop for reconciliation") from None


def report(db):
    results = {}
    gold = [t[1] for _, *pair in PAIRS for t in pair]
    for name in GROUPS:
        rows = db.execute("SELECT prediction,tokens_in,tokens_out,micro,ms FROM charges "
                          "WHERE job LIKE ? AND status!='pending' ORDER BY job",
                          ("S011-"+name+"-%",)).fetchall()
        if len(rows) != len(gold):
            print(name, "incomplete", len(rows))
            continue
        pred, a, b, cost, ms = zip(*rows)
        results[name] = pred
        print(name, "valid match changes both tokensIn Out micro meanMs",
              sum(bool(p) for p in pred), sum(p==y for p,y in zip(pred,gold)),
              sum(x!=y for x,y in zip(pred[::2],pred[1::2])),
              sum(pred[i:i+2]==tuple(gold[i:i+2]) for i in range(0,len(gold),2)),
              sum(a),sum(b),sum(cost),round(sum(ms)/len(ms)))
    for x,y in [("E3","E4"),("E3","E5"),("E6","E7"),("E3","E6"),("E6","E8"),("E8","E7"),("E4","E5")]:
        if x in results and y in results:
            triples = list(zip(results[x],results[y],gold))
            print(x,y,"fixed lost",sum(a!=c==b for a,b,c in triples),
                  sum(a==c!=b for a,b,c in triples))
    print(db.execute("SELECT status,count(*),sum(micro) FROM charges GROUP BY status").fetchall())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-synthetic", action="store_true")
    args = parser.parse_args()
    with closing(sqlite3.connect(LEDGER.as_uri()+"?mode=rw", uri=True)) as db:
        if args.live_synthetic:
            run(db, os.environ["DEEPSEEK_API_KEY"])
        report(db)
