"""S032 supplementary control: global prior instead of local cases."""
from src.candidate_cv import np, train_rows, positions, features, predict, tune, calibrate, scores
from concurrent.futures import ProcessPoolExecutor


def fold(f):
    data,_ = train_rows()
    rows = list(positions(data))
    result = []
    for role in ("seeker","supporter"):
        sample = [r for r in rows if r[2][-1][0]==role]
        fs = [features(data[d]["dialog"][:i],role_terms=True)[:3] for d,i,h,y in sample]
        inner = []
        for g in range(5):
            if g==f:
                continue
            p,k,y = predict(sample,fs,{f,g},g)
            labels = [r[-1]-1 for r in sample if r[0]%5 not in (f,g)]
            prior = (np.bincount(labels,minlength=8)+1)/(len(labels)+8)
            inner.append((p,k,y,np.broadcast_to(prior,p.shape)))
        p,k,y,b = (np.concatenate(z) for z in zip(*inner))
        t,a = tune(p,k,y)
        _,w = tune(p,b,y)
        meta,r,p,k,prior = predict(sample,fs,{f},f)
        d,i,y,dup = np.asarray(meta).T
        c = calibrate(p,t)
        probs = [c, (1-a)*c+a*k, (1-w)*c+w*prior, (1-a)*c+a*prior]
        sums = np.zeros((1040,21))
        np.add.at(sums,d,np.column_stack([np.ones(len(d))]+[scores(v,y)[0] for v in probs]))
        result.append(sums)
        print(f+1,role,round(a,5),round(w,5),flush=True)
    return sum(result)


if __name__=="__main__":
    with ProcessPoolExecutor(max_workers=3) as pool:
        sums = sum(pool.map(fold,range(5)))
    assert sums[:,0].sum()==14190
    draws = np.random.default_rng(512).multinomial(1040,np.full(1040,1/1040),size=5000).astype(float)
    print(sums.sum(0)[1:].reshape(4,5)/14190)
    for start in (11,16):
        delta = sums[:,6:11]-sums[:,start:start+5]
        print(start,np.percentile((draws@delta)/(draws@sums[:,0:1]),[2.5,97.5],axis=0))
