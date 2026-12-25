"""S032. Nested dialogue CV, no API, aggregate outputs only."""
from src.predictability import (train_rows, positions, features, identity, words,
    np, hstack, LogisticRegression, DictVectorizer, TfidfVectorizer)
from scipy.optimize import minimize_scalar
from scipy.special import softmax


def neighbors(x, q, y, prior):
    result = []
    for start in range(0, q.shape[0], 128):
        scores = (q[start:start+128] @ x.T).toarray()
        for s in scores:
            top = np.argsort(-s, kind="stable")[:30]
            mass = np.bincount(y[top], weights=s[top], minlength=8) + prior
            result.append(mass / mass.sum())
    return np.array(result)


def predict(rows, fs, exclude, valid):
    train = [j for j,r in enumerate(rows) if r[0]%5 not in exclude]
    assert valid in exclude
    test = [j for j,r in enumerate(rows) if r[0]%5 == valid]
    return fit_split(rows,fs,train,test,inner=len(exclude)>1)


def fit_split(rows,fs,train,test,inner=False):
    if {rows[j][0] for j in train} & {rows[j][0] for j in test}:
        raise ValueError("dialogue overlap")
    y = np.array([rows[j][3]-1 for j in train])
    prior = (np.bincount(y, minlength=8)+1)/(len(y)+8)
    def matrix(vec, k):
        return (vec.fit_transform([fs[j][k] for j in train]),
                vec.transform([fs[j][k] for j in test]))
    r, s = matrix(DictVectorizer(), 0)
    x, q = matrix(TfidfVectorizer(analyzer=identity, lowercase=False,
                                  min_df=3, sublinear_tf=True), 2)
    def fit(a,b):
        clf = LogisticRegression(C=1,max_iter=500,tol=1e-6).fit(a,y)
        if len(clf.classes_) != 8 or max(clf.n_iter_) >= 500:
            raise ValueError("fit failed")
        return clf.predict_proba(b)
    p = fit(hstack([r,x],format="csr"),hstack([s,q],format="csr"))
    k = neighbors(x,q,y,prior)
    labels = np.array([rows[j][3]-1 for j in test])
    if inner:
        return p,k,labels
    seen = {words(rows[j][2]) for j in train}
    meta = [(d,i,t-1,int(words(h) in seen)) for d,i,h,t in (rows[j] for j in test)]
    return meta,fit(r,s),p,k,prior


def calibrate(p,t):
    return softmax(np.log(p)/t,axis=1)


def tune(p,k,y):
    idx = np.arange(len(y)),y
    def opt(fn,lo,hi):
        loss = lambda v: -np.log(fn(v)[idx]).mean()
        sol = minimize_scalar(loss,bounds=(lo,hi),method="bounded")
        if not sol.success:
            raise ValueError("optimization")
        return min([lo,sol.x,hi],key=loss)
    t = opt(lambda v:calibrate(p,v),.5,3)
    c = calibrate(p,t)
    return t,opt(lambda a:(1-a)*c+a*k,0,1)


def run(data,rows):
    fs = [features(data[d]["dialog"][:i],role_terms=True)[:3] for d,i,h,y in rows]
    out = []
    for f in range(5):
        inner = [predict(rows,fs,{f,g},g) for g in range(5) if g!=f]
        t,a = tune(*(np.concatenate(z) for z in zip(*inner)))
        meta,r,p,k,prior = predict(rows,fs,{f},f)
        c = calibrate(p,t)
        m = (1-a)*c+a*k
        adj = c/prior
        print(f+1,len(meta),round(t,4),round(a,4),flush=True)
        out.extend(zip(meta,r,p,k,c,m,adj/adj.sum(axis=1,keepdims=True)))
    if len(set(v[0][:2] for v in out)) != len(rows):
        raise ValueError("coverage")
    return out


def scores(p,y):
    if not (np.all(p>0) and np.allclose(p.sum(axis=1),1)):
        raise ValueError("probability")
    order = np.argsort(-p,axis=1,kind="stable")
    hits = np.cumsum(order[:,:3]==y[:,None],axis=1)
    loss = -np.log2(p[np.arange(len(y)),y])
    brier = ((p-np.eye(8)[y])**2).sum(axis=1)
    conf = p.max(axis=1)
    bins = np.minimum(9,(10*conf).astype(int))
    ece = np.abs(np.bincount(bins,weights=conf-hits[:,0])).sum()/len(y)
    return np.column_stack((100*hits,loss,brier)),100*ece


def report(out,name,full=False):
    meta,*probs = map(np.asarray,zip(*out))
    d,i,y,dup = meta.T
    print(name,len(y))
    vals = {}
    for key,p in zip("RXKCMA",probs):
        val,ece = scores(p,y)
        vals[key] = val
        macro = np.mean([val[y==j,2].mean() for j in range(8)])
        print(key,np.r_[val.mean(0),ece,macro].round(5))
    if not full:
        return
    for j in range(8):
        print(j,(y==j).sum(),np.array([vals[v][y==j,:3].mean(0)
              for v in "CMA"]).round(2).flatten())
    for f in range(5):
        print("delta",f+1,(vals["M"]-vals["C"])[d%5==f].mean(0).round(5))
    rng = np.random.default_rng(512)
    draws = rng.multinomial(1040,np.full(1040,1/1040),size=5000).astype(float)
    den = draws@np.bincount(d,minlength=1040)
    for a,b in ("MC","XR","CX"):
        totals = np.zeros((1040,5))
        np.add.at(totals,d,vals[a]-vals[b])
        print(a+b,np.percentile((draws@totals)/den[:,None],[2.5,97.5],axis=0).round(6))


if __name__=="__main__":
    data,_ = train_rows()
    rows = list(positions(data))
    allout = []
    for role,n in (("seeker",11714),("supporter",2476)):
        sample = [r for r in rows if r[2][-1][0]==role]
        assert len(sample)==n
        out = run(data,sample)
        report(out,role)
        allout.extend(out)
    report([r for r in allout if r[0][1]>=8 and not r[0][3]],"late")
    report(allout,"all",True)
