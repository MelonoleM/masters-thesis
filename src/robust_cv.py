"""S036. Paired train-only nested CV with fold-wise loss limits."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
from src.repeat_frequency import (np, init, fit, join, assign, SEEDS, RARE, tune,
                                  calibrate, ProcessPoolExecutor)
from src.frequency_cv import rank, choose

COARSE = tuple(range(0,101,5))
FINE = sorted(set(COARSE).union(range(20)))
GAPS = (0,25,50,100,150,200,300)
METHODS = ("base","old","b05","b10","b15","b025","L","H","F","G","g01")


def guard(p,limit):
    order = np.argsort(-p,axis=1,kind="stable")
    top = order[:,:3].copy()
    if limit:
        idx = np.arange(len(p))
        rest = order[:,3:]
        best = rest[idx,np.isin(rest,RARE).argmax(1)]
        third = top[:,2]
        swap = ~np.isin(third,RARE) & (p[idx,third]-p[idx,best] <= limit)
        top[swap,2] = best[swap]
    return top


def coverage(order,y):
    return (order==y[:,None]).any(1).astype(int)


def select(stats,grid,worst=True):
    # Columns are n, rare n, total net hits, rare net hits.
    feasible = {}
    for v in grid:
        n,r,h,g = stats[v].T
        if h.sum()*400 < -n.sum() or np.any(200*h < -n):
            continue
        feasible[v] = ((g/r).min() if worst else 0,int(g.sum()),-v)
    return max(feasible,key=feasible.get)


def settings(p,b,y,fold,expected_folds=4):
    base = coverage(rank(p,b,0),y)
    rare = np.isin(y,RARE)
    _,z = np.unique(fold,return_inverse=True)
    n = np.bincount(z)
    r = np.bincount(z[rare],minlength=len(n))
    assert len(n)==expected_folds and r.min()>0
    def stats(order):
        delta = coverage(order,y)-base
        return np.column_stack((n,r,np.bincount(z,weights=delta),
                                np.bincount(z,weights=delta*rare))).astype(int)
    table = {v:stats(rank(p,b,v/100)) for v in FINE}
    gaps = {v:stats(guard(p,v/10000)) for v in GAPS}
    return dict(base=0,old=float(choose(p,b,y)),b05=.05,b10=.1,b15=.15,b025=.025,
                L=select(table,COARSE,False)/100,H=select(table,COARSE)/100,
                F=select(table,FINE)/100,G=select(gaps,GAPS)/10000,g01=.01)


def split(bank,f):
    inner,outer = [],[]
    for role in range(2):
        part = join([bank[f,g,role] for g in range(5) if g!=f])
        _,y,p,k,_ = part
        t,a = tune(p,k,y)
        for group,values in ((inner,part),(outer,bank[None,f,role])):
            d,y,p,k,b = values
            c = calibrate(p,t)
            group.append((d,y,b,c,(1-a)*c+a*k))
    return join(inner),join(outer)


def run(seed,bank):
    prior = json.loads(Path(f"studies/S035-{seed}.json").read_text())
    folds = assign(seed)
    saved = {"seed":seed,"C":[],"M":[]}
    by_doc = {}
    for f in range(5):
        (di,yi,bi,*pin),(d,y,b,*pout) = split(bank,f)
        assert np.all(folds[di]!=f) and np.all(folds[d]==f)
        rare = np.isin(y,RARE)
        for key,q,p in zip(("C","M"),pin,pout):
            params = settings(q,bi,yi,folds[di])
            h = []
            for name in METHODS:
                value = params[name]
                order = guard(p,value) if name in ("G","g01") else rank(p,b,value)
                assert np.array_equal(order[:,0],p.argmax(1))
                h.append(coverage(order,y))
            h = np.column_stack(h)
            allhits,rare_hits = h.sum(0).tolist(),h[rare].sum(0).tolist()
            if [len(y),int(rare.sum()),allhits[:5],rare_hits[:5]]!=prior[key]["folds"][f]:
                raise ValueError("S035 mismatch")
            saved[key].append(dict(params=params,n=len(y),rare=int(rare.sum()),
                                   hits=allhits,rhits=rare_hits))
            t = by_doc.setdefault(key,np.zeros((1040,2+2*len(METHODS))))
            np.add.at(t,d,np.column_stack((np.ones(len(y)),rare,h,h*rare[:,None])))
    assert by_doc["C"][:,:2].sum(0).tolist()==[14190,4412]
    draws = np.random.default_rng(512).multinomial(1040,np.full(1040,1/1040),size=5000).astype(float)
    saved["intervals"] = {}
    for key,t in by_doc.items():
        total = draws@t
        results = {}
        for name in ("base","b05","old"):
            scores = total[:,2:].reshape(len(draws),2,-1)
            diff = scores-scores[:,:,[METHODS.index(name)]]
            results[name] = np.percentile(100*diff/total[:,:2,None],[2.5,97.5],axis=0).round(5).tolist()
        saved["intervals"][key] = results
    saved["methods"] = METHODS
    return saved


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
            record = run(seed,bank)
            Path(f"studies/S036-{seed}.json").write_text(json.dumps(record)+"\n",encoding="utf8")
            for key in ("C","M"):
                group = record[key]
                print(seed,key,flush=True)
                for field in ("hits","rhits"):
                    counts = np.sum([v[field] for v in group],axis=0)
                    print(field,counts-counts[0],flush=True)


if __name__=="__main__":
    main()
