"""S006 aggregate diagnostics. No join between incompatible human and model IDs."""
import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = "qwen1.5-32B-Chat"


def swapped(a, b):
    scores = {"A>>B": 1, "A>B": 1, "B>>A": -1, "B>A": -1, "A=B": 0}
    x, y = scores[a], scores[b]
    if not x or not y:
        return "tie"
    if x != y:
        return "ref" if x > 0 else "other"
    return "first" if x > 0 else "second"


def main():
    import duckdb
    from collections import Counter, defaultdict
    db = duckdb.connect()
    with (ROOT / "data/catalog.csv").open(encoding="utf-8-sig") as f:
        catalog = {r[0]: r for r in csv.reader(f) if r}
    for name, code in (("m", "D013"), ("h", "D014")):
        entry = catalog[code]
        path = ROOT / "data/raw" / entry[5]
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != entry[6]:
                raise ValueError(code)
        db.read_parquet(str(path)).create_view(name)
    print("human rows, annotators, range, items, item-pairs, questions, without ref, direction matches")
    print(db.sql("""select count(*),count(distinct annotator_id),min(emobench_id),
        max(emobench_id),count(distinct emobench_id),count(distinct (emobench_id,
        least(first_completion_by, second_completion_by), greatest(first_completion_by,
        second_completion_by))),count(distinct question_id),
        count(*) filter(where not contains(first_completion_by||second_completion_by,'Qwen1.5-32B')),
        count(*) filter(where winner=if(pairwise_choice='model_a',first_completion_by,second_completion_by))
        from h""").fetchone())
    groups = defaultdict(dict)
    for item, judge, a, b, vote in db.sql("""select emobench_id,llm_judge,
            first_completion_by,second_completion_by,pairwise_choice from m""").fetchall():
        if (a == REF) == (b == REF):
            raise ValueError("reference")
        pair = groups[item, judge, b if a == REF else a]
        if (a == REF) in pair:
            raise ValueError("duplicate")
        pair[a == REF] = vote
    print("range", db.sql("select min(emobench_id),max(emobench_id) from m").fetchone())
    for omit in (False, True):
        counts = Counter()
        votes = defaultdict(Counter)
        for (item, judge, other), pair in groups.items():
            if omit and judge in (REF, other):
                continue
            result = swapped(pair[True], pair[False])
            counts[result] += 1
            votes[item, other][result] += 1
        print("exclude_self", omit, counts.total(), counts, "pairs", len(votes),
              "majority margins", Counter((v["ref"] > v["other"]) - (v["ref"] < v["other"])
                                           for v in votes.values()))


if __name__ == "__main__":
    main()
