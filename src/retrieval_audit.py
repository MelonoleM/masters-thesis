"""S039. Fixed-parameter attribution. Export aggregate counts only."""
from src.retrieval_audit_data import CACHE, np, Path, json
from src.robust_cv import RARE, rank


def mask(order):
    out = np.zeros((len(order),8),bool)
    np.put_along_axis(out,order,True,axis=1)
    return out


def generate(x):
    c,b,k = x["c"],x["b"],x["k"]
    a = x["a"][:,None]
    scores = dict(C=c,M=(1-a)*c+a*k,F=(1-a)*c+a*b)
    return {key+suffix:mask(rank(p,b,beta)) for key,p in scores.items()
            for suffix,beta in (("",0),("B",.05))}


def steps(train,dev):
    # columns: number of queries, changed sets, gained hits, lost hits
    def unpack(a):
        n,changed,g,l = np.asarray(a,float).T
        return n/n.sum(),changed/n,(g-l)/np.maximum(1,changed)
    w,p,r = unpack(train)
    v,q,s = unpack(dev)
    if np.any((p==0)&(q>0)):
        raise ValueError("no comparison support")
    return [100*float(z.sum()) for z in (w*p*r,v*p*r,v*q*r,v*q*s)]


def strata(y,changed,delta,masks):
    return [[int(z.sum()) for z in (m,m&changed,m&(delta>0),m&(delta<0))] for m in masks]


def flips(x,m,h):
    y,b,c,k,a = (x[j] for j in ("y","b","c","k","a"))
    blend = (1-a[:,None])*c+a[:,None]*k
    idx = np.arange(len(y))
    rare = np.isin(y,RARE)
    result = {}
    for u,v,sub in (("MB","CB",rare),("MB","M",y>=0),("MB","M",y==4)):
        chosen = (h[v]>h[u]) & sub
        added = m[u]&~m[v]
        top = np.argmax(np.where(added,blend/b**.05,-np.inf),axis=1)
        def diff(s):
            return s[idx,y]-s[idx,top]
        def stat(vals):
            return [int((vals[chosen]>0).sum()),float(vals[chosen].mean())] if chosen.any() else [0,None]
        old = c/b**.05 if v=="CB" else blend
        result[u+"-"+v+("-Q" if sub.sum()==(y==4).sum() else "")] = dict(
            n=int(chosen.sum()),before=stat(diff(old)),after=stat(diff(blend/b**.05)),
            gap_pp=np.percentile(100*diff(c if v=="CB" else blend)[chosen],[0,50,100]).tolist()
                if chosen.any() else [],
            cases=stat(diff(k)),prior=stat(diff(b)),
            competitor=np.bincount(top[chosen],minlength=8).tolist(),
            also_lost_prior=int((chosen&(h["FB"]==0)).sum()),
            lost_no_retrieval=int((chosen&(h["CB"]==0)).sum()),
            y_k=float(k[idx,y][chosen].sum()),other_k=float(k[idx,top][chosen].sum()),
            y_prior=float(b[idx,y][chosen].sum()),other_prior=float(b[idx,top][chosen].sum()))
    return result


def effects(d,rare,delta,draws):
    a = np.zeros((len(draws[0]),4))
    np.add.at(a,d,np.column_stack((np.ones(len(d)),rare,delta,delta*rare)))
    sample = draws@a
    estimate = 100*a.sum(0)[2:]/a.sum(0)[:2]
    ci = np.percentile(100*sample[:,2:]/sample[:,:2],[2.5,97.5],axis=0)
    return np.vstack([estimate,ci]).round(5).tolist()


def shuffle(x,rng,reps=500):
    y,c,b,k = (x[key] for key in ("y","c","b","k"))
    a = x["a"][:,None]
    blocks = 10*x["fold"]+5*x["role"]+x["stage"]
    idx = [np.flatnonzero(blocks==j) for j in np.unique(blocks)]
    rare = np.isin(y,RARE)
    res = []
    for _ in range(reps):
        z = np.arange(len(y))
        for g in idx:
            z[g] = rng.permutation(g)
        p = (1-a)*c+a*k[z]
        h = [np.any(rank(p,b,beta)==y[:,None],axis=1) for beta in (0,.05)]
        res.append([int(n) for v in h for n in (v.sum(),v[rare].sum())])
    res = np.array(res)
    res = np.column_stack((res,res[:,2:]-res[:,:2]))
    return np.vstack((np.mean(res,0),np.percentile(res,[2.5,97.5],axis=0))).round(3).tolist()


def exits(y,c,k,b,a,m,h):
    p = (1-a[:,None])*c+a[:,None]*k
    result = {}
    for j in range(8):
        removed = m["M"][:,j]&~m["MB"][:,j]
        replaced = m["MB"]&~m["M"]
        entered = m["MB"][:,j]&~m["M"][:,j]
        correct = removed&(y==j)
        result[j] = [int(removed.sum()),int(correct.sum()),
                     int((removed&replaced[np.arange(len(y)),y]).sum()),
                     int(entered.sum()),int((entered&(y==j)).sum()),
                     int((correct&(h["C"]==0)).sum()),float(p[removed,j].sum())]
    return result


def describe(name,x):
    d,y,b,k,c,count = (x[j] for j in ("d","y","b","k","c","count"))
    rare = np.isin(y,RARE)
    n = len(y)
    rows = np.arange(n)
    docs = len(set(d))
    draws = np.random.default_rng(512).multinomial(docs,np.full(docs,1/docs),5000).astype(float)
    m = generate(x)
    h = {j:v[rows,y].astype(int) for j,v in m.items()}
    base = {j:[int(t.sum()),int(t[rare].sum()),int(m[j][:,RARE].sum())] for j,t in h.items()}
    if name=="dev":
        assert [base[j][:2] for j in ("C","CB","M","MB")]==[[1174,137],[1172,147],[1179,129],[1168,133]]
    else:
        assert [base[j][:2] for j in ("C","CB","M","MB")]==[[8951,1011],[8942,1058],[8960,946],[8951,980]]
    out = dict(scores=base)
    for a,ref in (("MB","M"),("CB","C"),("MB","CB"),("M","C"),("FB","CB"),("MB","FB")):
        delta = h[a]-h[ref]
        change = (m[a]!=m[ref]).any(1)
        classes = strata(y,change,delta,[y==j for j in range(8)])
        by_role = strata(y,change,delta,[x["role"]==j for j in range(2)])
        stage = strata(y,change,delta,[x["stage"]==j for j in range(5)])
        diff = m[a].astype(int)-m[ref]
        added = diff>0
        lost = diff<0
        rec = dict(classes=classes,roles=by_role,stage=stage,ci=effects(d,rare,delta,draws),
                   total=strata(y,change,delta,[y>=0,rare])[0:2],
                   by_class_slots=diff.sum(0).tolist(),multi=int((added.sum(1)>1).sum()))
        for tag,q in (("loss",delta<0),("gain",delta>0),("rare_loss",(delta<0)&rare),
                      ("rare_gain",(delta>0)&rare)):
            target = count[rows,y]
            rec[tag] = dict(n=int(q.sum()),dialogs=len(set(d[q])),
                other=(added if "loss" in tag else lost)[q].sum(0).tolist(),
                no_case=int((q&(target==0)).sum()),
                target_votes=int(target[q].sum()),
                target_prior=float(b[rows,y][q].sum()),target_k=float(k[rows,y][q].sum()),
                sim=float(x["sim"][q].sum()))
        out[a+"-"+ref]=rec
    net = h["MB"]-h["M"]
    cross = net-h["CB"]+h["C"]
    out["interaction"] = effects(d,rare,cross,draws)
    out["flips"] = flips(x,m,h)
    out["exits"] = exits(y,c,k,b,x["a"],m,h)
    out["changes_by_role_class"] = strata(y,(m["MB"]!=m["M"]).any(1),net,
                              [(x["role"]==r)&(y==j) for r in range(2) for j in range(8)])
    out["interaction_by_class"] = np.bincount(y,weights=cross).astype(int).tolist()
    out["interaction_cells"] = np.bincount((h["MB"]-h["M"]+1)*3+h["CB"]-h["C"]+1,
                                           minlength=9).reshape(3,3).tolist()
    out["beta_reversal"] = [int(((net==v)&(h["C"]==h["MB"])).sum()) for v in (1,-1)]
    out["rare_mass"] = [float(z[rare][:,RARE].sum(1).mean()) for z in (c,b,k)]
    out["shuffled"] = shuffle(x,np.random.default_rng(390))
    return out


def main():
    result = {}
    for name in ("dev","train"):
        with np.load(CACHE/(name+".npz")) as z:
            result[name] = describe(name,dict(z))
        v = result[name]
        print(name,v["scores"],"shuffle",v["shuffled"],"interaction",v["interaction"])
        for pair in ("MB-M","CB-C","MB-CB","M-C","FB-CB","MB-FB"):
            print(pair,v[pair]["total"],v[pair]["ci"])
    result["decomposition"] = {}
    for pair in ("MB-M","CB-C","MB-CB","M-C"):
        result["decomposition"][pair] = {k:steps(result["train"][pair][k],result["dev"][pair][k])
                                        for k in ("classes","roles","stage")}
    print(result["decomposition"])
    Path("studies/S039-results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
