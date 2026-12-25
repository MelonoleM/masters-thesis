"""Summarize S036 paired comparisons; folds are descriptive, not independent."""
from src.robust_cv import np, json, Path, SEEDS, METHODS, Counter


def metrics(records,key):
    rows = [v[key] for v in records]
    def matrix(field):
        return np.asarray([[f[field] for f in row] for row in rows])
    n,r = matrix("n")[:,:,None],matrix("rare")[:,:,None]
    a,b = matrix("hits"),matrix("rhits")
    assert all(np.array_equal(np.asarray(v["methods"]),METHODS) for v in records)
    assert np.all(n.sum(1)==14190) and np.all(r.sum(1)==4412)
    def rate(x,y):
        return 100*x.sum(1)/y.sum(1)
    raw = np.stack([rate(a,n),rate(b,r),rate(a-b,n-r)],axis=-1)
    means = raw-raw[:,[0]]
    df,dr = 100*(a-a[:,:,[0]])/n,100*(b-b[:,:,[0]])/r
    both = (df>=-.5)&(dr>0)
    print(key,"mean changes (all/rare/common), worst, excess losses, rare+, joint, CI pass, zero, min round")
    lower = np.array([v["intervals"][key]["base"][0] for v in records])
    passed = (lower[:,0]>-.5)&(lower[:,1]>0)
    for j,name in enumerate(METHODS):
        values = Counter(f["params"][name] for row in rows for f in row)
        print(name,means[:,j].mean(0).round(4),round(df[:,:,j].min(),4),
              (df[:,:,j]<-.5).sum(),(dr[:,:,j]>0).sum(),both[:,:,j].sum(),
              passed[:,j].sum(),values[0],round(means[:,j,0].min(),4))
    for name in ("H","L","F","G"):
        j = METHODS.index(name)
        print(name,Counter(f["params"][name] for row in rows for f in row),
              means[:,j,:2].round(3).tolist())
        for base in ("b05","old"):
            ci = np.asarray([v["intervals"][key][base] for v in records])[:,:,:,j]
            print(base,"CI entirely positive/negative",(ci[:,0]>0).sum(0),(ci[:,1]<0).sum(0))
    return raw


def main():
    records = [json.loads(Path(f"studies/S036-{s}.json").read_text()) for s in SEEDS]
    c,m = [metrics(records,key) for key in ("C","M")]
    print("M minus C (overall, rare, common)")
    for j,name in enumerate(METHODS):
        print(name,(m-c)[:,j].mean(0).round(4))


if __name__=="__main__":
    main()
