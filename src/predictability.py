"""S030. Grouped probes, no retrieval, no remote API."""
import os
for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[name] = "1"

from collections import defaultdict
import re
import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from src.group_cv import train_rows, parts
from src.unified_dev import positions, LABELS, words


def stage(i):
    return sum(i>=k for k in (4,8,16,32))


def features(prefix, *, role_terms=False):
    h = prefix[-4:]
    role = "".join("S" if m["speaker"]=="supporter" else "U" for m in h)
    shape = {"stage":str(stage(len(prefix))), "roles":role}
    prev = next((m["annotation"]["strategy"] for m in reversed(prefix)
                 if m["speaker"]=="supporter"),"none")
    bags = []
    for j,m in enumerate(reversed(h)):
        w = re.findall("[a-z]+",m["content"].lower())
        terms = w + [a+"_"+b for a,b in zip(w,w[1:])]
        tag = m["speaker"] if role_terms else "s"
        bags.append([f"{j}{tag}:{v}" for v in terms])
    return shape,bags[0],sum(bags,[]),{"prior":prev}


def identity(x):
    return x


def estimate(data,train,valid,fold):
    allrows=train+valid
    n=len(train)
    y = np.array([r[3]-1 for r in train])
    fs = [features(data[d]["dialog"][:i]) for d,i,_,_ in allrows]
    def matrix(vec,col):
        values=[v[col] for v in fs]
        vec.fit(values[:n])
        return vec.transform(values)
    def tf(col):
        return matrix(TfidfVectorizer(analyzer=identity,lowercase=False,min_df=3,
                                      sublinear_tf=True),col)
    r = matrix(DictVectorizer(),0)
    x = tf(2)
    rng = np.random.default_rng(512+fold)
    perm = np.arange(len(allrows))
    for t in range(5):
        index = np.array([j for j,v in enumerate(fs[:n]) if v[0]["stage"]==str(t)],dtype=int)
        perm[index]=rng.permutation(index)
    def fit(*matrices):
        design = hstack(matrices,format="csr")
        clf=LogisticRegression(C=1,max_iter=500,tol=1e-6).fit(design[:n],y)
        if len(clf.classes_)!=8 or max(clf.n_iter_)>=500:
            raise ValueError("fit")
        return clf.predict_proba(design[n:])
    base=(np.bincount(y,minlength=8)+1)/(n+8)
    return {"B":np.tile(base,(len(valid),1)), "R":fit(r), "L":fit(r,tf(1)),
            "X":fit(r,x),"N":fit(r,x[perm]), "O":fit(r,x,matrix(DictVectorizer(),3))}


def cv(data,rows):
    out=[]
    for f,_,valid in parts(data,rows):
        train = [r for r in rows if r[0]%5!=f]
        seen = {words(r[2]) for r in train}
        preds=estimate(data,train,valid,f)
        for j,(d,i,h,y) in enumerate(valid):
            out.append((d,i,y-1,words(h) in seen,{k:v[j] for k,v in preds.items()}))
        print("fold",f+1,len(valid),flush=True)
    return out


def metrics(a):
    diag=a[...,:8]
    total=a[...,24]
    f1=(2*diag/np.maximum(1,a[...,8:16]+a[...,16:24])).mean(axis=-1)
    return np.stack([diag.sum(axis=-1)/total*100, f1*100,
                     a[...,25]/total*100, a[...,26]/total],axis=-1)


def totals(out,k):
    prob=np.array([r[-1][k] for r in out])
    y=np.array([r[2] for r in out])
    order=np.argsort(-prob,axis=1,kind="stable")
    truth=np.eye(8)[y]
    pred=np.eye(8)[order[:,0]]
    loss=-np.log2(prob[np.arange(len(y)),y])
    hit=(order[:,:3]==y[:,None]).any(axis=1)
    _,group=np.unique([r[0] for r in out],return_inverse=True)
    a=np.column_stack((truth*pred,truth,pred,np.ones(len(y)),hit,loss))
    t=np.zeros((max(group)+1,27))
    np.add.at(t,group,a)
    return t


def summary(out,title,full=True):
    ts={k:totals(out,k) for k in ("BRLXNO" if full else "BRX")}
    print(title,len(out),len(ts["B"]),flush=True)
    for k,t in ts.items():
        print(k,metrics(t.sum(axis=0)).round(4))
    if not full:
        return
    x=ts["X"].sum(axis=0)
    print("support",x[8:16].astype(int),"hits",x[:8].astype(int))
    n=len(ts["X"])
    rng=np.random.default_rng(512)
    draws=rng.multinomial(n,np.full(n,1/n),size=5000).astype(float)
    boot={k:metrics(draws@t) for k,t in ts.items()}
    for k in "BRLN":
        print("X-"+k,np.percentile(boot["X"]-boot[k],[2.5,97.5],axis=0).round(4))
    for f in range(5):
        v=[r for r in out if r[0]%5==f]
        print("fold",f+1,"acc F1 bits", [metrics(totals(v,k).sum(axis=0))[[0,1,3]].round(3).tolist() for k in "BRX"])
    summary([r for r in out if r[1]>=8 and not r[3]],title+" late-unique",False)


def main():
    data,_=train_rows()
    rows=list(positions(data))
    allout=[]
    for role,n in [("seeker",11714),("supporter",2476)]:
        sample=[r for r in rows if r[2][-1][0]==role]
        assert len(sample)==n
        out=cv(data,sample)
        summary(out,role)
        print("duplicate",sum(r[3] for r in out))
        allout.extend(out)
    summary(allout,"overall")


if __name__=="__main__":
    main()
