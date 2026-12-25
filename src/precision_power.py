"""S038. Clustered ratio precision for a paired Top-3 comparison."""
from src.precision_pairs import np, CACHE, json, Path, ProcessPoolExecutor
from scipy.special import softmax
from scipy.optimize import brentq
from scipy.stats import norm
from math import ceil

TARGETS = (None,0,-.1,-.25,-.4,-.5,-1)


def population(hist,target):
    x = np.array(hist,dtype=float)
    p = x[:,4]/x[:,4].sum()
    x = x[:,:4]
    if target is not None:
        score = x[:,2]-target*x[:,0]/100
        def weights(t):
            return softmax(np.log(p)+t*score)
        p = weights(brentq(lambda t:weights(t)@score,-100,100))
    means = p@x
    true = 100*means[2]/means[0]
    # SD of the dialogue influence function, percentage points.
    sd = np.sqrt(p@((100*x[:,2]-true*x[:,0])/means[0])**2)
    return x,p,float(true),float(sd)


def planning(sd,distance):
    return [ceil(((norm.ppf(.975)+norm.ppf(power))*sd/distance)**2)
            for power in (.8,.9)]


def classify(lo,hi):
    return np.mean(lo>-.5),np.mean(hi<-.5),np.mean(hi<0)


def simulate(hist,target,n,seed,trials=4000,reps=1000):
    x,p,truth,sd = population(hist,target)
    rng = np.random.default_rng(seed)
    assert trials%100==0
    results = []
    for block in range(trials//100):
        # 100 independent samples, shared bootstrap indices within one block.
        # Randomize indices anew for each block. No position-level resampling.
        sample = x[rng.choice(len(x),size=(100,n),p=p)]
        w = rng.multinomial(n,np.full(n,1/n),size=reps).astype(float)
        def interval(j):
            num = w@np.ascontiguousarray(sample[:,:,2+j].T)
            den = w@np.ascontiguousarray(sample[:,:,j].T)
            return np.percentile(100*num/den,[2.5,97.5],axis=0)
        lo,hi = interval(0)
        good,bad,below = classify(lo,hi)
        rare,joint = -1.,-1.
        if target is None:
            rare_lo,_ = interval(1)
            rare = np.mean(rare_lo>0)
            joint = np.mean((lo>-.5)&(rare_lo>0))
        results.append([good,bad,1-good-bad,below,rare,joint,np.mean((hi-lo)/2)])
    summary = np.mean(results,axis=0)
    vals = dict(zip(("pass","exceed","uncertain","below_zero","rare","joint","halfwidth"),
                    summary.tolist()))
    if target is not None:
        del vals["rare"],vals["joint"]
    vals.update(n=int(n),truth=truth,sd=sd,mcse_pass=float(np.std(np.array(results)[:,0],ddof=1)
                /np.sqrt(len(results))))
    if abs(truth+.5)>1e-7:
        vals["n80_90"] = planning(sd,abs(truth+.5))
    return vals


def task(args):
    key,hist,idx,n,seed = args
    target = TARGETS[idx]
    return key,("check80" if n!=130 else str(target)),simulate(hist,target,n,seed)


def main():
    source = json.loads(CACHE.read_text())
    output,jobs = {},[]
    for k,(key,hist) in enumerate(source["train"].items()):
        for j in range(len(TARGETS)):
            jobs.append((key,hist,j,130,38000+100*k+j))
        sd = population(hist,0)[3]
        jobs.append((key,hist,1,planning(sd,.5)[0],38000+100*k+99))
        dev = source["dev"][key]
        _,_,observed,noise = population(dev,None)
        sd0 = population(dev,0)[3]
        output[key] = {"dev":{"observed":observed,"se":noise/np.sqrt(129),
                        "null_n80_90":planning(sd0,.5),
                        "null_pass":float(norm.cdf(.5*np.sqrt(130)/sd0-norm.ppf(.975)))}}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for key,scenario,result in pool.map(task,jobs):
            output[key][scenario]=result
            print(key,scenario,result["n"],np.round([result[k] for k in
                  ("pass","exceed","uncertain","below_zero","halfwidth")],4),flush=True)
    Path("studies/S038-results.json").write_text(json.dumps(output,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
