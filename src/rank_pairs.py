"""S040 exploratory paired bootstrap on one draw per dialogue."""
from random import Random
from src.ranked_probe import Counter, sample, sqlite3, api, ARMS


def interval(gain,loss,n):
    rng = Random(4040)
    delta = [1]*gain+[-1]*loss+[0]*(n-gain-loss)
    v = sorted(sum(rng.choices(delta,k=n)) for _ in range(10000))
    return [round(100*x/n,2) for x in (gain-loss,v[249],v[9749])]


if __name__=="__main__":
    train,rows = sample()
    db = sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)
    preds = dict(db.execute("select job,prediction from charges where job like 'S040J-%' and status!='pending'"))
    z = "".join(str(y) for y,n in Counter(y for _,y in train).most_common(3))
    hit = {}
    for a in ARMS+"F":
        rr = [z if a=="F" else str(preds[f"S040J-{a}-{i:03}"] or "") for i in range(len(rows))]
        hit[a] = {i for i,(_,y) in enumerate(rows) if str(y) in rr[i]}
        print(a,len(hit[a]),sorted(Counter(rows[i][1] for i in hit[a]).items()))
    for a,b in ("BF","RF","RB","RM","DR","DB"):
        print(a+b,interval(len(hit[a]-hit[b]),len(hit[b]-hit[a]),len(rows)))
