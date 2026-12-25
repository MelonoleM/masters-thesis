"""One higher-cap retry for length only. Preserve original D scores."""
from src.context_probe import api, request, score, cases, interval, sys


def main(live):
    db=api.sqlite3.connect(api.LEDGER.as_uri()+"?mode=rw",uri=True)
    client=api.http.client.HTTPSConnection("api.deepseek.com",timeout=180)
    def get(job):
        return db.execute("select prediction,finish,micro,ms from charges join audit15 using(job) where job=?",(job,)).fetchone()
    paired=[]
    retries=0
    cost=0
    for i,(d,y,h,full) in enumerate(cases()):
        r=get(f"S017-D-{i:03}")
        if not r:
            break
        if r[1]=="length":
            job=f"S017-X-{i:03}"
            if live:
                request(db,client,job,full,True,8192)
            r=get(job)
            if not r:
                break
            retries+=1
            cost+=r[2]
        paired.append((d,y,r[0],get(f"S017-C-{i:03}")[0]))
    client.close()
    print("paired, retries, extra micro",len(paired),retries,cost)
    if len(paired)==61:
        print(score([(y,p) for d,y,p,q in paired]),interval(paired),sum(p==y!=q for d,y,p,q in paired),sum(q==y!=p for d,y,p,q in paired),sum(p is None for d,y,p,q in paired))
    print(db.execute("select status,count(*),sum(micro) from charges group by status").fetchall())


if __name__=="__main__":
    main(sys.argv[1:]==["--live"])
