"""S030 post hoc: prior adjustment and per-class ranking. No holdout."""
from src.predictability import (train_rows, positions, parts, features, identity,
    TfidfVectorizer, DictVectorizer, hstack, LogisticRegression, np, totals, metrics)
from sklearn.metrics import roc_auc_score, average_precision_score


def run(data,rows,role_terms=False):
    fs = {r[:2]:features(data[r[0]]["dialog"][:r[1]],role_terms=role_terms)[:3] for r in rows}
    out=[]
    for f,_,valid in parts(data,rows):
        train=[r for r in rows if r[0]%5!=f]
        n=len(train)
        z=[fs[r[:2]] for r in train+valid]
        def mat(vec,k):
            x=[v[k] for v in z]
            return vec.fit(x[:n]).transform(x)
        r=mat(DictVectorizer(),0)
        x=hstack([r,mat(TfidfVectorizer(analyzer=identity,lowercase=False,
                            min_df=3,sublinear_tf=True),2)],format="csr")
        y=[t[-1]-1 for t in train]
        prior=(np.bincount(y)+1)/(n+8)
        def fit(m):
            return LogisticRegression(C=1,max_iter=500,tol=1e-6).fit(m[:n],y).predict_proba(m[n:])
        s,p=fit(r),fit(x)
        for j,(d,i,h,label) in enumerate(valid):
            adjusted=p[j]/prior
            out.append((d,i,label-1,None,dict(R=s[j],X=p[j],A=adjusted/adjusted.sum())))
    return out


def report(out):
    rng=np.random.default_rng(512)
    n=len(totals(out,"R"))
    draws=rng.multinomial(n,np.full(n,1/n),size=5000).astype(float)
    delta=metrics(draws@totals(out,"X"))-metrics(draws@totals(out,"R"))
    print("paired",np.percentile(delta,[2.5,97.5],axis=0).round(4))
    for f in range(5):
        print("fold",f+1,metrics(totals([r for r in out if r[0]%5==f],"X").sum(axis=0)).round(3))
    for k in "RXA":
        r=totals(out,k).sum(axis=0)
        print(k,metrics(r).round(4),r[:8].astype(int),r[16:24].astype(int))
    y=np.eye(8)[[t[2] for t in out]]
    for k in "RX":
        v=np.array([t[-1][k] for t in out])
        print(k,"AUC",roc_auc_score(y,v,average=None).round(3),
              "AP",average_precision_score(y,v,average=None).round(3))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--role-terms",action="store_true")
    args=parser.parse_args()
    data,_=train_rows()
    rows=list(positions(data))
    allout=[]
    for role in ("seeker","supporter"):
        v=run(data,[r for r in rows if r[2][-1][0]==role],args.role_terms)
        print(role)
        report(v)
        allout.extend(v)
    report(allout)
