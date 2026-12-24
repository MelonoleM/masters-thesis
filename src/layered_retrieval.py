"""S009. Run with system Python and local cache. Aggregate results only."""
from src.window_vectors import data, vectors
from src.window_pilot import scores, vote, words


def segments(h, mode):
    return {"near": h[-4:], "old": h[:-4], "all": h}[mode]


def bm25(texts, n):
    import numpy as np
    from sklearn.feature_extraction.text import CountVectorizer
    v = CountVectorizer(tokenizer=str.split, token_pattern=None, dtype=np.float64)
    train = v.fit_transform(texts[:n]).tocsr()
    queries = v.transform(texts[n:])
    queries.data.fill(1)
    lengths = np.asarray(train.sum(axis=1)).ravel()
    idf = np.log((n+1)/(train.getnnz(axis=0)+.5))
    norm = np.repeat(.25+.75*lengths/lengths.mean(), np.diff(train.indptr))
    train.data = idf[train.indices]*(2.2*train.data/(train.data+1.2*norm))
    return (queries @ train.T).toarray()


def scale(mat):
    import numpy as np
    return mat / np.maximum(mat.max(axis=1, keepdims=True), 1e-15)


def pooled(windows, lookup, mode):
    import numpy as np
    out = np.zeros((len(windows), 384), dtype=np.float32)
    for i, h in enumerate(windows):
        for _, text in segments(h, mode):
            out[i] += lookup[text]
    return out/np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def distinct(order, ids, limit=5):
    seen = set()
    out = []
    for idx in order:
        if ids[idx] not in seen:
            seen.add(ids[idx])
            out.append(idx)
            if len(out) == limit:
                return out
    raise ValueError("insufficient training dialogues")


def main(lexical_only=False):
    import numpy as np
    from scipy.sparse import hstack
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from threadpoolctl import threadpool_limits

    train, dev, windows = data()
    n = len(train)
    labels = np.array([r[3]-1 for r in train])
    gold = np.array([r[3]-1 for r in dev])
    ids = np.array([r[0] for r in dev])
    draws = np.random.default_rng(23).integers(0, 130, size=(2000, 130))
    points, boots = {}, {}

    def report(name, pred, hit=None):
        mats = np.zeros((130, 8, 8), dtype=int)
        np.add.at(mats, (ids, gold, pred), 1)
        points[name] = scores(mats.sum(0))
        boots[name] = scores(mats[draws].sum(1))
        print(name, "Acc F1 Hit", round((pred == gold).mean()*100, 3),
              round(points[name]*100, 3), hit, flush=True)

    def classify(name, features):
        with threadpool_limits(limits=1):
            clf = LogisticRegression(class_weight="balanced", max_iter=500)
            clf.fit(features[:n], labels)
            if max(clf.n_iter_) >= 500:
                raise RuntimeError("convergence")
            report(name, clf.predict(features[n:]))

    def retrieve(name, sim):
        train_ids = [r[0] for r in train]
        nearest, unique = [], []
        for row in sim:
            order = np.argsort(-row, kind="stable")
            nearest.append(order[:5].copy())
            unique.append(distinct(order, train_ids))
        repeats = sum(len({train_ids[k] for k in row}) < 5 for row in nearest)
        print(name, "repeat queries", repeats)
        dedup = labels[np.array(unique)]
        report(name+"-unique", np.array([vote(row) for row in dedup]),
               round((dedup == gold[:, None]).any(axis=1).mean()*100, 3))
        choices = labels[np.stack(nearest)]
        report(name, np.array([vote(row) for row in choices]),
               round((choices == gold[:, None]).any(axis=1).mean()*100, 3))

    texts = {k: [" ".join(words(segments(h, k))) for h in windows]
             for k in ("near", "old", "all")}
    parts = []
    for k in ("near", "old"):
        vec = TfidfVectorizer(tokenizer=str.split, token_pattern=None,
                              min_df=2, sublinear_tf=True)
        vec.fit(texts[k][:n])
        parts.append(vec.transform(texts[k]))
    classify("Csplit", hstack(parts, format="csr"))
    near = bm25(texts["near"], n)
    retrieve("R4", near)
    retrieve("R8", bm25(texts["all"], n))
    retrieve("Rsplit", scale(near) + scale(bm25(texts["old"], n)))
    del near
    for key, ref in [("Csplit", .23986), ("R4", .19662), ("R8", .18869)]:
        if round(points[key], 5) != ref:
            raise ValueError("S008 mismatch "+key)
    pairs = [("Rsplit", "R4"), ("Rsplit", "Csplit")]
    if not lexical_only:
        lookup = vectors(windows)
        x = pooled(windows, lookup, "near")
        z = pooled(windows, lookup, "old")
        for suffix, matrix in [("4", x), ("8", pooled(windows, lookup, "all")),
                               ("split", np.hstack([x, z]))]:
            classify("L"+suffix, matrix)
            retrieve("V"+suffix, matrix[n:] @ matrix[:n].T)
        pairs.extend([("V4", "R4"), ("Vsplit", "V4"), ("Vsplit", "Lsplit"),
                      ("Lsplit", "Csplit"), ("Lsplit", "L4"), ("Vsplit", "Rsplit")])
    for x, y in pairs:
        print(x, y, round((points[x]-points[y])*100, 3),
              np.round(100*np.quantile(boots[x]-boots[y], [.025, .975]), 3))


if __name__ == "__main__":
    main()
