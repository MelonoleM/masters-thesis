"""S038. Recreate paired outcome histograms without exporting dialogue identifiers."""
from random import Random
from src.robust_cv import (np, init, fit, split, settings, assign, coverage, guard, rank,
    RARE, combinations, ProcessPoolExecutor, Path, json)
from src.frequency_transfer import probabilities, train_rows, read_split
from src.robust_freeze import PARAMS

CACHE = Path("outputs/S038-hist.json")


def paired(d,y,b,c,m,params,size,check=None):
    result = {}
    rare = np.isin(y,RARE)
    for key,p in (("C",c),("M",m)):
        base = coverage(guard(p,0),y)
        for label,order in (("B",rank(p,b,.05)),("G",guard(p,params[key]))):
            hit = coverage(order,y)
            if check is not None:
                for name,h in (("base",base),("b05" if label=="B" else "G",hit)):
                    j = check["methods"].index(name)
                    rec = check[key][check["fold"]]
                    assert (h.sum(),h[rare].sum())==(rec["hits"][j],rec["rhits"][j])
            net = hit-base
            t = np.zeros((size,4),dtype=int)
            np.add.at(t,d,np.column_stack((np.ones_like(y),rare,net,net*rare)))
            result[key+label]=t
    return result


def training():
    check = json.loads(Path("studies/S036-0.json").read_text())
    bank = {}
    jobs = list(combinations(range(5),1))+list(combinations(range(5),2))
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        for excluded,results in pool.map(fit,[(0,j) for j in jobs]):
            for role,parts in enumerate(results):
                for g,part in zip(excluded,parts):
                    other = next((f for f in excluded if f!=g),None)
                    bank[other,g,role] = part
    folds = assign(0)
    parts = []
    for f in range(5):
        (di,yi,bi,*pin),outer = split(bank,f)
        assert np.all(folds[di]!=f) and np.all(folds[outer[0]]==f)
        params = {key:settings(p,bi,yi,folds[di])["G"] for key,p in zip(("C","M"),pin)}
        check["fold"]=f
        parts.append(paired(*outer,params,1040,check))
    return {k:sum(v[k] for v in parts) for k in parts[0]}


def development():
    params = json.loads(PARAMS.read_text())
    train,_ = train_rows()
    raw = list(read_split("D001"))
    Random(42).shuffle(raw)
    assert train==raw[:1040]
    meta,b,c,m = probabilities(raw[:1170],params)
    data = paired(meta[:,0]-1040,meta[:,2],b,c,m,{k:params[k]["gap"] for k in "CM"},130)
    check = json.loads(Path("studies/S037-results.json").read_text())
    boot = np.random.default_rng(512).multinomial(130,np.full(130,1/130),size=5000)
    for key,t in data.items():
        a = boot@t
        ci = np.percentile(100*a[:,2:]/a[:,:2],[2.5,97.5],axis=0)
        np.testing.assert_allclose(ci,check["pairs"][key+"-"+key[0]]["ci"])
    return data


def histogram(t):
    assert (t[:,0]>0).all()
    rows,counts = np.unique(t,axis=0,return_counts=True)
    return np.column_stack((rows,counts)).tolist()


if __name__=="__main__":
    result = {}
    for name,fn in (("dev",development),("train",training)):
        data = fn()
        result[name] = {k:histogram(t) for k,t in data.items()}
        print(name,{k:t.sum(0).tolist() for k,t in data.items()},flush=True)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(result),encoding="utf8")
