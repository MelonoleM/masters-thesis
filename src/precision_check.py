"""S038 exploratory replication checks, without fitting or selection."""
from src.precision_power import population, planning, CACHE, Path, json, np, norm
from src.repeat_frequency import SEEDS


def check():
    source = json.loads(CACHE.read_text())
    result = {}
    for index,key in enumerate(source["train"]):
        rng = np.random.default_rng(38210+index)
        x,p,_,_ = population(source["train"][key],None)
        dev = np.asarray(source["dev"][key])
        n,rare,hit,rhit = dev[:,4]@dev[:,:4]
        counts = []
        for _ in range(100):
            a = x[rng.choice(len(x),size=(1000,130),p=p)].sum(1)
            counts.append((a[:,2]*n<=hit*a[:,0]).sum())
        approx = []
        for seed in SEEDS:
            record = json.loads(Path(f"studies/S036-{seed}.json").read_text())
            j = record["methods"].index("b05" if key[1]=="B" else "G")
            lo,hi = np.array(record["intervals"][key[0]]["base"])[:,0,j]
            sd = (hi-lo)*np.sqrt(1040)/(2*norm.ppf(.975))
            approx.append(planning(sd,.5)[0])
        result[key] = dict(lower_tail=float(sum(counts)/100000),width_n80=approx)
    return result


if __name__=="__main__":
    stats = check()
    print(stats)
    Path("studies/S038-check.json").write_text(json.dumps(stats,indent=2)+"\n",encoding="utf8")
