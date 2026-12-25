"""S035. Train-only repeated nested dialogue CV. Store aggregate results only."""
import json
from itertools import combinations
from pathlib import Path
from src.frequency_cv import (np, train_rows, positions, features, tune, calibrate,
                              choose, hits, RARE, ProcessPoolExecutor)
from src.candidate_cv import fit_split

SEEDS = (0,513,514,515,516)
DEV = np.array([308,110,321,306,343,120,93,178])
NET = {"C": [-6,6,-9,-11,-11,7,2,4], "M": [-2,4,-4,-7,-12,6,1,6]}
GROUPS = []


def assign(seed):
    folds = np.arange(1040)%5
    if seed:
        np.random.default_rng(seed).shuffle(folds)
    return folds


def init():
    data,_ = train_rows()
    rows = list(positions(data))
    for role in ("seeker","supporter"):
        sample = [r for r in rows if r[2][-1][0]==role]
        fs = [features(data[d]["dialog"][:i],role_terms=True)[:3] for d,i,h,y in sample]
        GROUPS.append((sample,fs))


def fit(job):
    seed,excluded = job
    folds = assign(seed)
    results = []
    for rows,fs in GROUPS:
        train = [j for j,r in enumerate(rows) if folds[r[0]] not in excluded]
        valid = [j for j,r in enumerate(rows) if folds[r[0]] in excluded]
        p,k,y = fit_split(rows,fs,train,valid,inner=True)
        prior = (np.bincount([rows[j][-1]-1 for j in train],minlength=8)+1)/(len(train)+8)
        d = np.array([rows[j][0] for j in valid])
        results.append(tuple((d[m],y[m],p[m],k[m],np.broadcast_to(prior,(m.sum(),8)))
                             for m in (folds[d]==g for g in excluded)))
    return excluded,results


def join(parts):
    return tuple(np.concatenate(z) for z in zip(*parts))


def prepare(bank,f=None):
    groups = []
    for role in range(2):
        inner = [bank[f,g,role] for g in range(5) if g!=f]
        _,y,p,k,_ = join(inner)
        t,a = tune(p,k,y)
        def transform(part):
            d,y,p,k,prior = part
            c = calibrate(p,t)
            return d,y,prior,c,(1-a)*c+a*k
        groups.append(transform(join(inner)))
        if f is not None:
            groups.append(transform(bank[None,f,role]))
    _,y,b,c,m = join(groups if f is None else groups[::2])
    beta = [float(choose(p,b,y)) for p in (c,m)]
    if f is None:
        return beta
    d,y,b,c,m = join(groups[1::2])
    scores = [np.column_stack([hits(p,b,y,v)[:,2] for v in (0,w,.05,.10,.15)])
              for p,w in zip((c,m),beta)]
    return beta,(d,y,*scores)


def decompose(y,delta,net):
    per_class = np.bincount(y,weights=delta)/np.bincount(y)
    return [float(delta.mean()*100),float(per_class@DEV*100/DEV.sum()),100*sum(net)/int(DEV.sum())]


def summarize(seed,bank):
    choices,parts = zip(*(prepare(bank,f) for f in range(5)))
    d,y,c,m = join(parts)
    assert len(y)==14190 and np.isin(y,RARE).sum()==4412 and len(set(d))==1040
    rare = np.isin(y,RARE)
    result = dict(seed=seed,full=prepare(bank),inner=choices)
    rng = np.random.default_rng(3500+seed)
    draws = np.stack([rng.choice(1040,130,replace=False) for _ in range(5000)])
    for name,h in (("C",c),("M",m)):
        fixed = h[:,4]-h[:,0]
        agg = np.column_stack([np.bincount(d),np.bincount(d,weights=fixed)])
        sub = agg[draws].sum(1)
        rates = 100*sub[:,1]/sub[:,0]
        levels = decompose(y,fixed,NET[name])
        result[name] = dict(hits=h.sum(0).tolist(),rare=h[rare].sum(0).tolist(),
            levels=levels,net_by_class=np.bincount(y,weights=fixed).astype(int).tolist(),
            quantiles=np.percentile(rates,[2.5,50,97.5]).tolist(),
            lower=float(np.mean(rates<=levels[2])),
            folds=[[int(len(v)),int(np.isin(v,RARE).sum()),x.sum(0).tolist(),
                    x[np.isin(v,RARE)].sum(0).tolist()]
                   for _,v,*pair in parts for x in [pair[int(name=="M")]]])
    if seed==0:
        assert result["C"]["hits"]==[8951,8956,8942,8932,8920]
        assert result["M"]["hits"]==[8960,8954,8951,8946,8932]
        assert result["full"]==[.15,.15]
    return result


def main():
    jobs = list(combinations(range(5),1))+list(combinations(range(5),2))
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        for seed in SEEDS:
            bank = {}
            for excluded,results in pool.map(fit,[(seed,j) for j in jobs]):
                for role,parts in enumerate(results):
                    for g,part in zip(excluded,parts):
                        other = next((f for f in excluded if f!=g),None)
                        bank[other,g,role] = part
            record = summarize(seed,bank)
            Path(f"studies/S035-{seed}.json").write_text(json.dumps(record)+"\n",encoding="utf8")
            print(seed,record["full"],record["inner"],flush=True)
            for key in ("C","M"):
                print(key,{k:v for k,v in record[key].items() if k!="folds"},flush=True)


if __name__=="__main__":
    main()
