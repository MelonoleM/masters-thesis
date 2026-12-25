"""S037. Refit the S036 selection rule on training-only five-fold predictions."""
import json
from pathlib import Path
from src.frequency_dev import LOCK, ROLES, oof, ProcessPoolExecutor, calibrate, tune, np
from src.robust_cv import settings, RARE

PARAMS = Path("studies/S037-params.json")


def freeze():
    previous = json.loads(LOCK.read_text())
    with ProcessPoolExecutor(max_workers=5) as pool:
        folds = list(pool.map(oof,range(5)))
    groups = []
    result = {"beta":.05}
    for role,parts in zip(ROLES,zip(*folds)):
        f = np.concatenate([np.full(len(part[0]),j) for j,part in enumerate(parts)])
        y,p,k,b = (np.concatenate(v) for v in zip(*parts))
        t,a = tune(p,k,y)
        np.testing.assert_allclose([t,a],previous[role],rtol=1e-6)
        result[role] = previous[role]
        t,a = result[role]
        c = calibrate(p,t)
        groups.append((f,y,b,c,(1-a)*c+a*k))
    f,y,b,c,m = (np.concatenate(v) for v in zip(*groups))
    assert len(y)==14190 and np.isin(y,RARE).sum()==4412
    for key,p in (("C",c),("M",m)):
        rules = settings(p,b,y,f,expected_folds=5)
        assert rules["old"]==previous[key] and rules["b05"]==result["beta"]
        result[key] = {"gap":rules["G"],"old":rules["old"]}
    return result


if __name__=="__main__":
    params = freeze()
    if PARAMS.exists():
        if json.loads(PARAMS.read_text())!=params:
            raise ValueError("frozen parameters differ")
    else:
        with PARAMS.open("x",encoding="utf8") as f:
            json.dump(params,f,indent=2)
            f.write("\n")
    print(params)
