"""S037. Frozen development comparisons, aggregated by dialogue."""
import json
from random import Random
from pathlib import Path
from src.frequency_transfer import probabilities, train_rows, read_split
from src.robust_freeze import PARAMS
from src.robust_cv import np, RARE, guard, rank


def compare(d,y,a,b,draws):
    delta = a-b
    rare = np.isin(y,RARE)
    data = np.column_stack((np.ones(len(d)),rare,delta,delta*rare))
    rows = np.zeros((draws.shape[1],4))
    np.add.at(rows,d,data)
    boot = draws@rows
    interval = np.percentile(100*boot[:,2:]/boot[:,:2],[2.5,97.5],axis=0)
    means = 100*data[:,2:].sum(0)/data[:,:2].sum(0)
    return dict(delta=means.tolist(),ci=interval.tolist(),
                gain_loss=[int((delta==v).sum()) for v in (1,-1)],
                rare_dialogues=[int((rows[:,3]*v>0).sum()) for v in (1,-1)])


def evaluate(data,params):
    meta,b,c,m = probabilities(data,params)
    d,i,y,dup = meta.T
    d = d-1040
    assert len(set(zip(d,i)))==len(d)==1779 and set(d)==set(range(130))
    rare = np.isin(y,RARE)
    assert rare.sum()==501
    draws = np.random.default_rng(512).multinomial(130,np.full(130,1/130),size=5000).astype(float)
    masks = {"first":np.arange(len(y))<1482,"extra":np.arange(len(y))>=1482,
             "late":(i>=8)&(dup==0)}
    results = dict(counts=np.bincount(y).tolist(),scores={},pairs={})
    vals = {}
    for name,p in (("C",c),("M",m)):
        base = guard(p,0)
        orders = {"":base,"B":rank(p,b,params["beta"]),"G":guard(p,params[name]["gap"]),
                  "old":rank(p,b,params[name]["old"])}
        if name=="M" and params["C"]["gap"]!=params["M"]["gap"]:
            orders["same"] = guard(p,params["C"]["gap"])
        for suffix,order in orders.items():
            key = name+suffix
            keep = 2 if suffix in ("G","same") else 1
            assert np.array_equal(base[:,:keep],order[:,:keep])
            hits = np.cumsum(order==y[:,None],axis=1)
            vals[key] = hits[:,2]
            changed = (np.sort(base,axis=1)!=np.sort(order,axis=1)).any(1)
            results["scores"][key] = dict(hits=hits.sum(0).tolist(),rare=int(hits[rare,2].sum()),
                changed=int(changed.sum()),classes=np.bincount(y,weights=hits[:,2]).astype(int).tolist())
            print(key,results["scores"][key])
    assert [(vals[k].sum(),vals[k][rare].sum()) for k in ("C","Cold","M","Mold")]==[
        (1174,137),(1156,156),(1179,129),(1171,146)]
    pairs = [(a+x,a) for a in ("C","M") for x in ("B","G","old")]
    pairs.extend([("CG","CB"),("MG","MB"),("MB","CB"),("MG","CG"),("M","C")])
    if "Msame" in vals:
        pairs.append(("Msame","CG"))
    for a,ref in pairs:
        result = compare(d,y,vals[a],vals[ref],draws)
        diff = vals[a]-vals[ref]
        result["slices"] = {k:[int(mask.sum()),int((rare&mask).sum()),int(diff[mask].sum()),
                               int(diff[rare&mask].sum())] for k,mask in masks.items()}
        results["pairs"][a+"-"+ref] = result
        print(a,ref,np.array([result["delta"],*result["ci"]]).round(4).flatten(),
              result["gain_loss"],result["rare_dialogues"],result["slices"])
    return results


if __name__=="__main__":
    params = json.loads(PARAMS.read_text())
    train,_ = train_rows()
    data = list(read_split("D001"))
    Random(42).shuffle(data)
    assert train==data[:1040]
    results = evaluate(data[:1170],params)
    Path("studies/S037-results.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf8")
