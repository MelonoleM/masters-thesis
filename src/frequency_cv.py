"""S033. Nested prior adjustment for a fixed three-candidate budget."""
from concurrent.futures import ProcessPoolExecutor
from src.candidate_cv import train_rows, positions, features, predict, tune, calibrate, np

GRID = np.arange(21)/20
RARE = [1,5,6,7]


def rank(p, prior, beta, lock=True):
    scores = p / prior**beta
    if lock:
        scores[np.arange(len(p)),p.argmax(1)] = np.inf
    return np.argsort(-scores,axis=1,kind="stable")[:,:3]


def hits(p, prior, y, beta, lock=True):
    return np.cumsum(rank(p,prior,beta,lock)==y[:,None],axis=1)


def choose(p, prior, y, lock=True, budget=.0025):
    base = hits(p,prior,y,0).sum(0)
    rare = np.isin(y,RARE)
    best = -1
    for b in GRID:
        h = hits(p,prior,y,b,lock)
        if min((h.sum(0)-base)[[0,2]]) < -budget*len(y):
            continue
        value = h[rare,2].sum()
        if value > best:
            best, beta = value,b
    return beta


def prepare(data, rows, f):
    fs = [features(data[d]["dialog"][:i],role_terms=True)[:3] for d,i,h,y in rows]
    inner = []
    for g in range(5):
        if f==g:
            continue
        p,k,y = predict(rows,fs,{f,g},g)
        labels = [r[-1]-1 for r in rows if r[0]%5 not in (f,g)]
        prior = (np.bincount(labels,minlength=8)+1)/(len(labels)+8)
        inner.append((p,k,y,np.broadcast_to(prior,p.shape)))
    p,k,y,b = (np.concatenate(z) for z in zip(*inner))
    t,a = tune(p,k,y)
    c = calibrate(p,t)
    meta,_,x,z,prior = predict(rows,fs,{f},f)
    u = calibrate(x,t)
    return (y,b,c,(1-a)*c+a*k), (np.asarray(meta),np.broadcast_to(prior,u.shape),u,(1-a)*u+a*z)


def fold(f):
    data,_ = train_rows()
    rows = list(positions(data))
    groups = [prepare(data,[r for r in rows if r[2][-1][0]==role],f)
              for role in ("seeker","supporter")]
    (y,b,c,m),(meta,prior,C,M) = [[np.concatenate(z) for z in zip(*part)]
                                  for part in zip(*groups)]
    assert np.all(meta[:,0]%5==f)
    target = meta[:,2]
    result,weights = {},{}
    for name,inner,outer in (("C",c,C),("M",m,M)):
        for suffix,lock,budget in (("p",True,.0025),("free",False,.0025),("zero",True,0)):
            beta = choose(inner,b,y,lock,budget)
            weights[name+suffix] = beta
            result[name+suffix] = hits(outer,prior,target,beta,lock)
        result[name] = hits(outer,prior,target,0)
        for beta in (.05,.1,.15,.2,.3,.5,1.):
            result[name+str(beta)] = hits(outer,prior,target,beta)
    result["Msame"] = hits(M,prior,target,weights["Cp"])
    print("fold",f+1,{k:float(v) for k,v in weights.items()},flush=True)
    return meta,result


def report(results):
    meta = np.concatenate([r[0] for r in results])
    d,i,y,dup = meta.T
    assert len(meta)==len(set(zip(d,i)))==14190 and len(set(d))==1040
    rare = np.isin(y,RARE)
    assert rare.sum()==4412
    vals = {k:np.concatenate([r[1][k] for r in results]) for k in results[0][1]}
    assert [vals[k][:,2].sum() for k in ("C","M")]==[8951,8960]
    print("top1/2/3, rare, common, macro, hits3, rare hits")
    for key,h in vals.items():
        cls = [h[y==j,2].mean() for j in range(8)]
        print(key,(100*np.r_[h.mean(0),h[rare,2].mean(),h[~rare,2].mean(),np.mean(cls)]).round(4),
              h[:,2].sum(),h[rare,2].sum())
        if key in ("C","M","Cp","Mp"):
            print("classes",(np.array(cls)*100).round(2))
    draws = np.random.default_rng(512).multinomial(1040,np.full(1040,1/1040),size=5000).astype(float)
    den = draws@np.column_stack([np.bincount(d),np.bincount(d),np.bincount(d[rare],minlength=1040)])
    for a,b in (("Cp","C"),("Mp","M"),("Mp","Cp"),("Msame","Cp"),("Czero","C"),("Mzero","M")):
        delta = vals[a]-vals[b]
        totals = np.zeros((1040,3))
        np.add.at(totals,d,np.column_stack([delta[:,0],delta[:,2],delta[:,2]*rare]))
        ci = np.percentile(100*(draws@totals)/den,[2.5,97.5],axis=0)
        print(a,b,"CI 1/3/rare",ci.round(4).flatten())
        print("fold net 3,rare",np.array([totals[f::5,1:].sum(0) for f in range(5)]).astype(int).tolist())
        late = (i>=8)&(dup==0)
        print("late",delta[late,2].sum(),delta[late&rare,2].sum(),late.sum(),(late&rare).sum())


if __name__=="__main__":
    with ProcessPoolExecutor(max_workers=5) as pool:
        report(list(pool.map(fold,range(5))))
