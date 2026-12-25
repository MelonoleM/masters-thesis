"""S035. Summarize repeated partitions without treating them as new data."""
from collections import Counter
from src.repeat_frequency import np, SEEDS, DEV, NET, RARE, Path, json

# Counts in S032, in LABELS order.
TRAIN = np.array([2242,1008,2518,2359,2659,1172,866,1366])


def describe(records):
    n = 14190
    rare = 4412
    print("seeds",[v["seed"] for v in records])
    dd = {}
    for arm,key in enumerate(("C","M")):
        betas = np.array([v["inner"] for v in records])[:,:,arm]
        print(key,"full",[v["full"][arm] for v in records],"folds",Counter(betas.ravel().tolist()))
        rows = [v[key] for v in records]
        h,r = [np.array([v[field] for v in rows]) for field in ("hits","rare")]
        changes = np.stack([100*h/n,100*r/rare,100*(h-r)/(n-rare)],axis=2)
        dd[key] = changes
        delta = changes-changes[:,0:1,:]
        print("baseline then deltas (overall rare common)",np.vstack([changes[:,0].mean(0),
              delta[:,1:].mean(0)]).round(4))
        levels = np.array([v["levels"] for v in rows])
        np.testing.assert_allclose(levels[:,0],delta[:,4,0])
        path = np.column_stack([delta[:,1,0],levels])
        print("auto fixed reweighted dev",path.round(4))
        print("mean levels",path.mean(0).round(4),"steps",np.diff(path,axis=1).mean(0).round(4))
        by_class = np.mean([v["net_by_class"] for v in rows],axis=0)/TRAIN
        dev_rates = np.asarray(NET[key])/DEV
        print("reverse: dev response at train mix",round(100*dev_rates@TRAIN/n,4))
        print("within-class contributions to residual",
              (100*(dev_rates-by_class)*DEV/DEV.sum()).round(4))
        print("rare auto/fixed",delta[:,[1,4],1].round(3))
        print("draws",np.array([v["quantiles"]+[v["lower"]] for v in rows]).round(4))
        folds = [row for v in rows for row in v["folds"]]
        norms = np.array([[a,b] for a,b,_,_ in folds])
        counts = np.array([[x,y] for _,_,x,y in folds])
        diffs = 100*(counts-counts[:,:,:1])/norms[:,:,None]
        print("fold min, max, overall losses >0.5, rare gains")
        for j in (1,4):
            print(j,diffs[:,:,j].min(0).round(4),diffs[:,:,j].max(0).round(4),
                  sum(diffs[:,0,j]<-.5),sum(diffs[:,1,j]>0))
    print("M-C baseline auto .05 .1 .15", (dd["M"]-dd["C"]).mean(0).round(4))


if __name__=="__main__":
    records = [json.loads(Path(f"studies/S035-{s}.json").read_text()) for s in SEEDS]
    describe(records)
    describe(records[1:])
