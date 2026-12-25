"""S039 post hoc diagnostics only. No tuning or changes to the frozen rankings."""
from src.retrieval_audit import np, CACHE, Path, json, generate, RARE


def replay(x):
    y,d = x["y"],x["d"]
    m = generate(x)
    h = {k:v[np.arange(len(y)),y].astype(int) for k,v in m.items()}
    rare = np.isin(y,RARE)
    net = h["MB"]-h["M"]
    lost_q = m["M"][:,4]&~m["MB"][:,4]
    other = net.copy()
    other[lost_q] = 0
    result = {}
    for k,v in (("question",net*lost_q),("rest",other)):
        result[k] = dict(net=int(v.sum()),rare=int(v[rare].sum()),
                         gain=int((v>0).sum()),loss=int((v<0).sum()))
    result["retrieval_gains_reversed"] = int(((net<0)&(h["C"]==0)).sum())
    result["rare_retrieval_losses_recovered"] = int(((net>0)&(h["C"]==1)&rare).sum())
    result["question_loss_docs"] = len(np.unique(d[lost_q&(net<0)]))
    t = np.zeros((len(np.unique(d)),5))
    np.add.at(t,d,np.column_stack([np.ones(len(y)),net,net*lost_q,other,net-h["CB"]+h["C"]]))
    return result,t


def main():
    out = {}
    rng = np.random.default_rng(391)
    diff = 0
    for name,sign in (("dev",1),("train",-1)):
        with np.load(CACHE/(name+".npz")) as z:
            out[name],t = replay(dict(z))
        n = len(t)
        draws = rng.multinomial(n,np.full(n,1/n),size=5000).astype(float)
        boot = draws@t
        diff += sign*100*boot[:,1:]/boot[:,0:1]
    out["dev_minus_train_ci"] = np.percentile(diff,[2.5,97.5],axis=0).round(4).tolist()
    print(out)
    Path("studies/S039-replay.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
