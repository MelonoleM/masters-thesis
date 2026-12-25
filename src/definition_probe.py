"""Exploratory separation of definitions and examples."""
from src.context_probe import api, request, cases, score, interval, sys, messages
from collections import Counter


def main(live):
    db=api.sqlite3.connect(api.LEDGER.as_uri()+"?mode=rw",uri=True)
    client=api.http.client.HTTPSConnection("api.deepseek.com",timeout=60)
    rows=[]
    for i,(d,y,h,_) in enumerate(cases()):
        job=f"S017-E-{i:03}"
        if live:
            request(db,client,job,h,False)
        def read(k):
            return db.execute("select prediction from charges where job=? and status!='pending'",(k,)).fetchone()[0]
        rows.append((d,y,read(job),read(f"S016-1-FN-{i:03}"),read(f"S017-B-{i:03}")))
    client.close()
    print(score([(y,e) for d,y,e,a,b in rows]),Counter(y for d,y,e,a,b in rows if y==e))
    for pairs in ([(d,y,e,a) for d,y,e,a,b in rows],[(d,y,b,e) for d,y,e,a,b in rows]):
        print(interval(pairs),sum(y==p and y!=q for d,y,p,q in pairs),sum(y!=p and y==q for d,y,p,q in pairs))
    print(db.execute("select status,count(*),sum(micro) from charges group by status").fetchall())


if __name__=="__main__":
    main(sys.argv[1:]==["--live"])
