"""Run python -m src.cpsdd_stages. Outputs aggregate CSV only."""
from collections import Counter, defaultdict
import csv
import sys
from src.cpsdd_near import audit
from src.cpsdd_overlap import read_split

LABELS = "安慰鼓励 引导提问 结尾语言 建议方法 推荐音乐 推荐电影 推荐书方 其他推荐 先问候语".split()
STAGES = ["首次", "其余早期", "后续"]


def targets(row):
    first = True
    d = row["dialog"]
    for i in range(1, len(d)):
        if d[i-1]["speaker"] == "用户" and d[i]["speaker"] == "系统":
            label = d[i]["annotation"]["strategy"]
            if label not in LABELS:
                raise ValueError("Unknown strategy")
            yield first, i <= 4, label
            first = False


def summarize(rows, levels=None):
    groups = defaultdict(Counter)
    dialogs = Counter()
    matches = iter(levels) if levels is not None else None
    for row in rows:
        seen = set()
        for first, early, label in targets(row):
            stage = STAGES[0 if first else 1 if early else 2]
            bands = ["全部"]
            if matches is not None:
                f, e, level = next(matches)
                if (f, e) != (first, early):
                    raise ValueError("Window alignment mismatch")
                for limit, threshold in [(1, "80"), (2, "90")]:
                    kind = "同文" if level == 4 else "近似" if level >= limit else "其余"
                    bands.append(threshold + kind)
            for band in bands:
                groups[stage, band][label] += 1
                seen.add((stage, band))
        dialogs.update(seen)
    if matches is not None and next(matches, None) is not None:
        raise ValueError("Extra window")
    return [(stage, band, dialogs[stage, band], c.total(), *[c[k] for k in LABELS])
            for (stage, band), c in sorted(groups.items(), key=lambda x: (STAGES.index(x[0][0]), x[0][1]))]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["集合", "阶段", "分层", "对话", "目标", *LABELS])
    for result in summarize(read_split("D012")):
        writer.writerow(["训练", *result])
    levels = []
    audit(read_split("D002"), read_split("D012"),
          on_level=lambda f, e, s: levels.append((f, e, s)))
    for result in summarize(read_split("D002"), levels):
        writer.writerow(["开发", *result])
