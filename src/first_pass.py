"""Local aggregate-only feasibility check. Run from the repository root."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import heapq
import json
import math
import random
import re


def read(name):
    data = Path("data/raw", name + "-20261218.json").read_bytes()
    print(name, len(data), hashlib.sha256(data).hexdigest())
    return json.loads(data)


def audit(rows):
    msgs = [m for row in rows for m in row["dialog"]]
    print("dialogs/messages", len(rows), len(msgs))
    print("roles", Counter(m["speaker"] for m in msgs))
    print("empty", sum(not m["content"].strip() for m in msgs))
    print("strategies", Counter(m["annotation"].get("strategy") for m in msgs))
    print("feedback", Counter(m["annotation"].get("feedback") for m in msgs))
    print("distinct dialogs", len({tuple(m["content"] for m in r["dialog"]) for r in rows}))


def samples(rows):
    for r in rows:
        dialog = r["dialog"]
        for i, m in enumerate(dialog):
            if not i or m["speaker"] != "supporter" or dialog[i-1]["speaker"] != "seeker":
                continue
            label = m["annotation"].get("strategy")
            context = " ".join(x["content"] for x in dialog[max(0, i-4):i])
            words = tuple(re.findall("[a-z]+", context.lower()))
            if words and label:
                yield words, label


def evaluate(rows):
    rng = random.Random(42)
    rng.shuffle(rows)
    train = list(samples(rows[:1040]))
    dev = list(samples(rows[1040:1170]))
    seen = {x for x, _ in train}
    print("train/dev/overlap", len(train), len(dev), sum(x in seen for x, _ in dev))
    labels = [y for x, y in train]
    perm = labels.copy()
    rng.shuffle(perm)
    counts = Counter(labels)
    assert len(counts) == 8
    tf = defaultdict(Counter)
    index = defaultdict(list)
    avg = sum(len(x) for x, y in train)/len(train)
    for i, (words, y) in enumerate(train):
        tf[y].update(words)
        for w, f in Counter(words).items():
            index[w].append((i, 2.2*f/(f+1.2*(.25+.75*len(words)/avg))))
    totals = {y: sum(tf[y].values())+len(index) for y in counts}
    idf = {w: math.log((len(train)+1)/(len(posts)+.5)) for w, posts in index.items()}
    results = defaultdict(Counter)
    for x, y in dev:
        if x in seen:
            continue
        freq = Counter(w for w in x if w in index)
        def logprob(c):
            return math.log(counts[c])+sum(n*math.log((tf[c][w]+1)/totals[c]) for w,n in freq.items())
        scores = [0.0]*len(train)
        for w in freq:
            for i, f in index[w]:
                scores[i] += idf[w]*f
        top = heapq.nlargest(5, range(len(scores)), key=scores.__getitem__)
        def vote(seq):
            return Counter(seq).most_common(1)[0][0]
        for model, pred in [("majority", max(counts,key=counts.get)), ("NB", max(counts,key=logprob)),
                            ("random", vote(rng.sample(labels,5))), ("BM25", vote(labels[i] for i in top)),
                            ("shuffled", vote(perm[i] for i in top))]:
            results[model][y,pred] += 1
    for name, cm in results.items():
        gold = {c:sum(cm[c,p] for p in counts) for c in counts}
        guesses = {c:sum(cm[p,c] for p in counts) for c in counts}
        f1 = sum(2*cm[c,c]/max(1,gold[c]+guesses[c]) for c in counts)/len(counts)
        print(name, "accuracy", round(sum(cm[c,c] for c in counts)/sum(cm.values()),5),
              "macro-F1", round(f1,5), "recall", {c:round(cm[c,c]/max(1,gold[c]),3) for c in counts})


if __name__ == "__main__":
    es = read("ESConv")
    audit(es)
    evaluate(es)
    cn = read("CPsDD-dev")
    audit(cn)
    print("unique scenarios", len({r["situation"] for r in cn}))
    print("paths", len({str(r["dialog_path"]) for r in cn}))
    print("missing labels", sum(not m["annotation"]["strategy"] for r in cn for m in r["dialog"] if m["speaker"]=="系统"))
