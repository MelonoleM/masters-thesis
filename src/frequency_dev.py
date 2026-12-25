"""S034. Freeze on training OOF predictions, then evaluate the dev partition."""
import json
from pathlib import Path
from src.frequency_cv import (np, train_rows, positions, features, predict, tune,
                              calibrate, choose, RARE, ProcessPoolExecutor)

LOCK = Path("studies/S034-params.json")
ROLES = ("seeker", "supporter")


def inputs(data,role):
    rows = [r for r in positions(data) if r[2][-1][0]==role]
    fs = [features(data[d]["dialog"][:i],role_terms=True)[:3] for d,i,h,y in rows]
    return rows,fs


def oof(f):
    data,_ = train_rows()
    out = []
    for role in ROLES:
        rows,fs = inputs(data,role)
        meta,_,p,k,b = predict(rows,fs,{f},f)
        out.append((np.array(meta)[:,2],p,k,np.broadcast_to(b,p.shape)))
    return out


def freeze():
    with ProcessPoolExecutor(max_workers=5) as pool:
        folds = list(pool.map(oof,range(5)))
    params = {}
    groups = []
    for role,parts in zip(ROLES,zip(*folds)):
        y,p,k,prior = (np.concatenate(v) for v in zip(*parts))
        t,a = tune(p,k,y)
        params[role] = [float(t),float(a)]
        c = calibrate(p,t)
        groups.append((y,prior,c,(1-a)*c+a*k))
    y,prior,c,m = (np.concatenate(v) for v in zip(*groups))
    assert len(y)==14190 and np.isin(y,RARE).sum()==4412
    for key,p in (("C",c),("M",m)):
        params[key] = float(choose(p,prior,y))
    return params


if __name__=="__main__":
    params = freeze()
    print(params)
    if not LOCK.exists():
        with LOCK.open("x",encoding="utf8") as file:
            json.dump(params,file,indent=2)
            file.write("\n")
    elif json.loads(LOCK.read_text())!=params:
        raise ValueError("parameters differ from frozen values")
