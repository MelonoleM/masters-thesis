"""S039. Recover S036 original OOF and S037 development scores, local only."""
from random import Random
from src.robust_cv import (np, Path, json, init, fit, join, tune, calibrate,
                           combinations, ProcessPoolExecutor)
from src.frequency_dev import inputs, ROLES, train_rows
from src.frequency_transfer import partition, read_split, fit_split
from src.robust_freeze import PARAMS
from src.candidate_cv import identity, TfidfVectorizer

CACHE = Path("outputs/S039")


def votes(fs,train,test,rows):
    vec = TfidfVectorizer(analyzer=identity,lowercase=False,min_df=3,sublinear_tf=True)
    x = vec.fit_transform([fs[j][2] for j in train])
    q = vec.transform([fs[j][2] for j in test])
    labels = np.array([rows[j][3]-1 for j in train])
    out = []
    for i in range(0,len(test),128):
        for s in (q[i:i+128]@x.T).toarray():
            top = np.argsort(-s,kind="stable")[:30]
            top = top[s[top]>0]
            out.append((np.bincount(labels[top],minlength=8),np.bincount(labels[top],
                        weights=s[top],minlength=8),s.max()))
    return tuple(map(np.asarray,zip(*out)))


def collect(data,bank=None):
    cfg = json.loads(PARAMS.read_text())
    groups = []
    for r,role in enumerate(ROLES):
        rows,fs = inputs(data,role)
        for f in (range(5) if bank else [-1]):
            def heldout(j):
                d = rows[j][0]
                return d%5==f if bank else d>=1040
            train = [j for j in range(len(rows)) if not heldout(j)]
            test = [j for j in range(len(rows)) if heldout(j)]
            if bank:
                _,yy,pp,kk,_ = join([bank[f,g,r] for g in range(5) if g!=f])
                t,a = tune(pp,kk,yy)
                d,y,p,k,b = bank[None,f,r]
                assert np.array_equal(d,[rows[j][0] for j in test])
                assert np.array_equal(y,[rows[j][3]-1 for j in test])
            else:
                t,a = cfg[role]
                meta,_,p,k,prior = fit_split(rows,fs,train,test)
                b = np.broadcast_to(prior,p.shape)
                d,_,y,_ = np.array(meta).T
                d = d-1040
            count,mass,sim = votes(fs,train,test,rows)
            np.testing.assert_allclose((mass+b)/(mass.sum(1,keepdims=True)+1),k)
            c = calibrate(p,t)
            groups.append(dict(d=d,y=y,c=c,k=k,b=b,a=np.full(len(y),a),count=count,sim=sim,
                               role=np.full(len(y),r),fold=np.full(len(y),f),
                               stage=np.array([int(fs[j][0]["stage"]) for j in test])))
    return {key:np.concatenate([g[key] for g in groups]) for key in groups[0]}


def main():
    CACHE.mkdir(parents=True,exist_ok=True)
    train,_ = train_rows()
    raw = list(read_split("D001"))
    Random(42).shuffle(raw)
    assert raw[:1040]==train
    partition(raw[:1170])
    np.savez(CACHE/"dev.npz",**collect(raw[:1170]))
    print("dev done",flush=True)
    bank = {}
    jobs = list(combinations(range(5),1))+list(combinations(range(5),2))
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        for excluded,results in pool.map(fit,[(0,j) for j in jobs]):
            for role,parts in enumerate(results):
                for g,part in zip(excluded,parts):
                    other = next((f for f in excluded if f!=g),None)
                    bank[other,g,role] = part
    np.savez(CACHE/"train.npz",**collect(train,bank))
    print("train done")


if __name__=="__main__":
    main()
