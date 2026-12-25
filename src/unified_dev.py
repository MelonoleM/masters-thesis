"""S022. Reuse S021 and add only non-initial supporter continuations."""
import argparse
import sqlite3
from random import Random
from src.dev_census import BLOCK, api, batches, read_split, run, split, summarize
from src.strategy_pilot import LABELS, words


def positions(dialogs):
    for j, row in enumerate(dialogs):
        dialog = row["dialog"]
        for i, msg in enumerate(dialog):
            if i and msg["speaker"] == "supporter":
                h = [(v["speaker"], v["content"]) for v in dialog[max(0,i-4):i]]
                yield j, i, h, LABELS.index(msg["annotation"]["strategy"]) + 1


def groups():
    raw = list(read_split("D001"))
    Random(42).shuffle(raw)
    rows = list(positions(raw[1040:1170]))
    first = [r for r in rows if r[2][-1][0] == "seeker"]
    extra = [r for r in rows if r[2][-1][0] == "supporter"]
    _, old, _, seen = split()
    if first != old or len(extra) != 297 or len(rows) != 1779:
        raise ValueError("unexpected windows")
    return first, extra, seen


def additional(rows, arms):
    if arms != "BR" or any(h[-1][0] != "supporter" for _, _, h, _ in rows):
        raise ValueError("continuations only")
    for batch in batches(rows, arms):
        yield {job.replace("S021-", "S022-", 1): v for job, v in batch.items()}


def paired(db, study, rows):
    pred = dict(db.execute("SELECT job,prediction FROM charges WHERE job LIKE ? AND status!='pending'",
                           (study+"-%",)))
    if len(pred) != 2*len(rows):
        raise ValueError(f"{study} incomplete: {len(pred)}")
    return [(d, y, pred[f"{study}-R-{i:04}"], pred[f"{study}-B-{i:04}"])
            for i, (d, _, _, y) in enumerate(rows)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args()
    if args.dry and args.live:
        parser.error("choose one mode")
    first, extra, seen = groups()
    print("first, continued, overlap", len(first), len(extra),
          sum(words(h) in seen for _, _, h, _ in extra))
    mode = "rw" if args.live else "ro"
    with sqlite3.connect(api.LEDGER.as_uri()+"?mode="+mode, uri=True) as db:
        old = paired(db, "S021", first)
        if [sum(r[k] == r[1] for r in old) for k in (2,3)] != [377,377]:
            raise ValueError("S021 mismatch")
        if args.dry:
            jobs = [k for batch in additional(extra, "BR") for k in batch]
            if len(jobs) != 594 or len(set(jobs)) != 594:
                raise ValueError("job IDs")
            print("planned", len(jobs))
            return
        if args.live:
            run(db, extra, "BR", factory=additional, width=BLOCK)
        new = paired(db, "S022", extra)
        for name, part in [("all", old+new), ("first", old), ("continued", new),
                           ("filtered", [r for r,t in zip(old+new, first+extra) if words(t[2]) not in seen])]:
            print(name, "correct B/R", [sum(r[k]==r[1] for r in part) for k in (3,2)])
            summarize(part)
        print(db.execute("SELECT status,count(*),sum(micro) FROM charges WHERE job LIKE 'S022-%' GROUP BY status").fetchall())


if __name__ == "__main__":
    main()
