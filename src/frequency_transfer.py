"""S034. Evaluate frozen training-only parameters without tuning on dev."""
from random import Random
import json
from src.frequency_dev import LOCK, ROLES, inputs, train_rows, calibrate, np
from src.frequency_cv import hits, rank, RARE
from src.unified_dev import read_split
from src.candidate_cv import fit_split


def partition(data):
    if len(data)!=1170:
        raise ValueError("expected train + dev only")
    keys = {tuple((m["speaker"],m["content"]) for m in row["dialog"]) for row in data}
    if len(keys)!=len(data):
        raise ValueError("duplicate dialogue")


def probabilities(data,params):
    partition(data)
    blocks = []
    for role,n in zip(ROLES,(1482,297)):
        rows,fs = inputs(data,role)
        train = [j for j,r in enumerate(rows) if r[0]<1040]
        dev = [j for j,r in enumerate(rows) if r[0]>=1040]
        if len(dev)!=n:
            raise ValueError("dev positions")
        meta,_,x,k,prior = fit_split(rows,fs,train,dev)
        t,a = params[role]
        c = calibrate(x,t)
        blocks.append((np.array(meta),np.broadcast_to(prior,c.shape),c,(1-a)*c+a*k))
    return tuple(np.concatenate(z) for z in zip(*blocks))


def evaluate(data,params):
    meta,b,c,m = probabilities(data,params)
    y = meta[:,2]
    results = {}
    for key,p,beta in [("C",c,0),("Cp",c,params["C"]),("M",m,0),
                       ("Mp",m,params["M"]),("Msame",m,params["C"])]:
        if not np.array_equal(rank(p,b,beta)[:,0],p.argmax(1)):
            raise ValueError("changed first choice")
        results[key] = hits(p,b,y,beta)
    return meta,results


def report(meta,vals):
    d,i,y,dup = meta.T
    d = d-1040
    assert len(set(zip(d,i)))==1779 and set(d)==set(range(130))
    rare = np.isin(y,RARE)
    late = (i>=8)&(dup==0)
    print("class counts",np.bincount(y))
    for k,h in vals.items():
        cls = np.bincount(y,weights=h[:,2])/np.bincount(y)
        print(k,h.sum(0),h[rare,2].sum(),(100*np.r_[h.mean(0),h[rare,2].mean(),
              h[~rare,2].mean(),cls.mean()]).round(4),"classes",(100*cls).round(2))
    draws = np.random.default_rng(512).multinomial(130,np.full(130,1/130),size=5000).astype(float)
    for a,b in (("Cp","C"),("Mp","M"),("Mp","Cp"),("Msame","Cp"),("M","C")):
        delta = vals[a]-vals[b]
        groups = np.zeros((130,6))
        np.add.at(groups,d,np.column_stack((np.ones(len(y)),rare,~rare,
                                           delta[:,0],delta[:,2],delta[:,2]*rare)))
        v = draws@groups
        ci = np.percentile(100*v[:,3:]/v[:,[0,0,1]],[2.5,97.5],axis=0)
        print(a,b,"CI 1/3/rare",ci.round(4).flatten())
        for name,mask in (("all",i>0),("first",np.arange(len(y))<1482),
                          ("extra",np.arange(len(y))>=1482),("late",late)):
            print(name,"n rare net rareNet",mask.sum(),(mask&rare).sum(),
                  delta[mask,2].sum(),delta[mask&rare,2].sum())
        print("rare gain/loss",sum(delta[rare,2]==1),sum(delta[rare,2]==-1),
              "rare dialogue +/-",sum(groups[:,5]>0),sum(groups[:,5]<0))


if __name__=="__main__":
    params = json.loads(LOCK.read_text())
    train,_ = train_rows()
    raw = list(read_split("D001"))
    Random(42).shuffle(raw)
    assert train == raw[:1040]
    report(*evaluate(raw[:1170],params))
