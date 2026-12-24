"""Count visible history only. Run python -m src.esconv_history."""
import random
import re
from src.cpsdd_overlap import read_split
from src.first_pass import samples


def history(roles):
    cut = max(0, len(roles) - 4)
    if not cut:
        return "short", 0
    old = roles[:cut]
    ends = sum(roles[j] == "seeker" and roles[j+1] != "seeker"
               for j in range(cut))
    return ("older" if "seeker" in old else "support_only"), ends


def main():
    rows = list(read_split("D001"))
    assert len(rows) == 1300
    random.Random(42).shuffle(rows)
    seen = {x for x, _ in samples(rows[:1040])}
    dev = rows[1040:1170]
    targets = []
    for idx, row in enumerate(dev):
        d = row["dialog"]
        for i in range(1, len(d)):
            if d[i-1]["speaker"] != "seeker" or d[i]["speaker"] != "supporter":
                continue
            text = " ".join(m["content"] for m in d[max(0, i-4):i])
            x = tuple(re.findall("[a-z]+", text.lower()))
            if x and d[i]["annotation"].get("strategy"):
                targets.append((idx, x, *history([m["speaker"] for m in d[:i]])))
    assert [t[1] for t in targets] == [x for x, _ in samples(dev)]
    for group in (targets, [t for t in targets if t[1] not in seen]):
        def count(items):
            return len(items), len({t[0] for t in items})
        print("all", count(group))
        for key in ("short", "support_only", "older"):
            print(key, count([t for t in group if t[2] == key]))
        print("two_complete", count([t for t in group if t[3] >= 2]))


if __name__ == "__main__":
    main()
