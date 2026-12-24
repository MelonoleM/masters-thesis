"""Paired dialogue bootstrap for S012. Offline only."""
from collections import defaultdict
from random import Random
from src.cue_pilot import batches, api, metrics


def main(batches=batches):
    db = api.sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro", uri=True)
    groups = defaultdict(lambda: defaultdict(list))
    for job, k, dialog, y, _ in batches():
        row = db.execute("select prediction from charges where job=? and status in ('ok','invalid')", (job,)).fetchone()
        if not row:
            raise RuntimeError("incomplete experiment")
        groups[dialog][k].append((y,row[0]))
    rng = Random(512)
    diffs = defaultdict(list)
    print("dialogs",len(groups))
    for _ in range(5000):
        sample = rng.choices(list(groups.values()), k=len(groups))
        scores = {k:metrics([pair for d in sample for pair in d[k]]) for k in ("E3","E4","E5")}
        for base in ("E3","E4"):
            for field in ("accuracy","macro_f1"):
                diffs[base,field].append(scores["E5"][field]-scores[base][field])
    for name,values in diffs.items():
        values.sort()
        print(name,values[125],values[4874])


if __name__ == "__main__":
    main()
