"""S008 post hoc, only reorder older dev features."""
from collections import defaultdict
import random
from src.window_pilot import docs, cases, read_split, words, scores


def shuffle_plan(group, lengths, rng):
    strata = defaultdict(list)
    plan = list(range(len(group)))
    for k, (_, i, _, _) in enumerate(group):
        if i > 4:
            strata[min(i-4, 4)].append(k)
    for indices in strata.values():
        indices.sort(key=lengths.__getitem__)
        for start in range(0, len(indices), 30):
            chunk = indices[start:start+30]
            shifts = list(range(1, len(chunk)))
            rng.shuffle(shifts)
            for offset in shifts:
                dest = chunk[offset:] + chunk[:offset]
                if all(group[i][0] != group[j][0] for i, j in zip(chunk, dest)):
                    for i, j in zip(chunk, dest):
                        plan[i] = j
                    break
    return plan


def main():
    import numpy as np
    from scipy.sparse import hstack
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from threadpoolctl import threadpool_limits
    rows = list(read_split("D001"))
    random.Random(42).shuffle(rows)
    tr, dv = rows[:1040], rows[1040:1170]
    a = list(cases(tr))
    seen = {words(r[2]) for r in a}
    b = [r for r in cases(dv) if words(r[2]) not in seen]
    train, dev = [], []
    for width in (4, 8):
        vec = TfidfVectorizer(tokenizer=str.split, token_pattern=None, min_df=2, sublinear_tf=True)
        train.append(vec.fit_transform(docs(tr, a, width, width == 8)))
        texts = list(docs(dv, b, width, width == 8))
        dev.append(vec.transform(texts))
    lengths = [len(t.split()) for t in texts]
    with threadpool_limits(limits=1):
        clf = LogisticRegression(class_weight="balanced", max_iter=500)
        clf.fit(hstack(train, format="csr"), [r[3]-1 for r in a])
    gold = [r[3]-1 for r in b]

    def evaluate(plan):
        x = hstack([dev[0], dev[1][plan]], format="csr")
        cm = np.zeros((8, 8), dtype=int)
        np.add.at(cm, (gold, clf.predict(x)), 1)
        return scores(cm)

    original = evaluate(list(range(len(b))))
    if round(original, 5) != .23986:
        raise ValueError("original score mismatch")
    rng = random.Random(230)
    values = []
    for _ in range(20):
        plan = shuffle_plan(b, lengths, rng)
        values.append(evaluate(plan))
    print("intact", original, "swapped", sum(i != j for i, j in enumerate(plan)),
          "nonempty", sum(r[1] > 4 for r in b), "min/mean/max",
          min(values), np.mean(values), max(values))


if __name__ == "__main__":
    main()
