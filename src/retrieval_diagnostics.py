"""Offline S018 retrieval and strategy diagnostics, aggregate output only."""
from collections import Counter
from src.paired_baselines import api, sqlite3, cases, data, Examples, ARMS
from src.strategy_pilot import metrics


def diagnose():
    db=sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)
    bank=Examples([(x,y) for _,_,x,y in data()[0]])
    rows=list(cases())
    def preds(prefix):
        return [r[0] for r in db.execute(
            "select prediction from charges where job like ? and status!='pending' order by job",
            (prefix+"-%",))]
    gold=[r[1] for r in rows]
    print("gold",Counter(gold))
    for k in ARMS:
        p=preds("S018-"+k)
        if len(p)==len(rows):
            print(k,"pred",Counter(p),"correct",Counter(y for y,z in zip(gold,p) if y==z))
    for k,key in [("F","E4"),("R","E5")]:
        p=preds("S018-"+k)
        labels=[[z for x,z in bank.groups(h)[key]] for _,_,h,_ in rows]
        print(k,"examples",Counter(z for ex in labels for z in ex),
              "coverage",sum(y in ex for y,ex in zip(gold,labels)),
              "top1",sum(y==ex[0] for y,ex in zip(gold,labels)),
              "plurality",sum(y==Counter(ex).most_common(1)[0][0] for y,ex in zip(gold,labels)))
        if len(p)==len(rows):
            print(k,"in examples",sum(q in ex for q,ex in zip(p,labels)),
                  "coverage vs hit",Counter((y in ex,q==y) for q,y,ex in zip(p,gold,labels)))
    prior=preds("S017-B")
    now=preds("S018-B")
    if len(now)==len(prior)==61:
        print("B repeat changed",sum(p!=q for p,q in zip(now,prior)))
    print("majority class",metrics([(y,3) for y in gold])["accuracy"])


if __name__=="__main__":
    diagnose()
