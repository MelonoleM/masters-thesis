"""Post-hoc Pro label name diagnostic. No new ESConv fields."""
from src.api_audit import api, PRO, NAMES, CHECK, samples, prompt, classify, score, Counter, re, sys, json


def names(msg):
    system=msg[0]["content"]
    for i,label in enumerate(NAMES,1):
        system=system.replace(f"{i} {label}:", f"{label}:")
    msg[0]["content"]=system.replace("Return exactly one digit from 1 to 8 without explanation.",
        "Return exactly one strategy name as written above, without the colon, definition or explanation.")
    return msg


def main(live):
    assert api.LEDGER.is_file()
    db=api.sqlite3.connect(api.LEDGER)
    client=api.http.client.HTTPSConnection("api.deepseek.com",timeout=45)
    tasks=[(i+1,classify([],t)) for i,t in enumerate(CHECK)]+[(y,prompt(h,[])) for _,_,h,y in samples()]
    rows=[]
    for i,(y,msg) in enumerate(tasks):
        job=f"S015name-{i:03}"
        if live:
            if api.date.today()!=api.RATE_DATE: raise RuntimeError("rates")
            if i==8 and score(rows)[0]<0.75: raise RuntimeError("controls")
            key=api.os.environ["DEEPSEEK_API_KEY"]
            if api.reserve(db,job,PRO):
                start=api.time.monotonic()
                body=json.dumps(dict(model=PRO,messages=names(msg),thinking={"type":"disabled"},temperature=0,max_tokens=32,stream=False))
                client.request("POST","/chat/completions",body,{"Authorization":"Bearer "+key,"Content-Type":"application/json"})
                r=client.getresponse()
                if r.status!=200: raise RuntimeError(r.status)
                reply=json.loads(r.read())
                c=reply["choices"][0]
                raw=c["message"]["content"].strip()
                if i<8: print(i,repr(raw))
                c["message"]["content"]=str(NAMES.index(raw)+1) if raw in NAMES else ""
                db.execute("insert into audit15 values(?,?,?,?)",(job,reply["model"],bool(c["message"].get("reasoning_content")),c["finish_reason"]))
                api.settle(db,job,reply,round(1000*(api.time.monotonic()-start)),PRO)
        row=db.execute("select prediction from charges where job=? and status!='pending'",(job,)).fetchone()
        if row: rows.append((y,row[0]))
    client.close()
    if len(rows)==108:
        print(score(rows[:8]),score(rows[8:]),Counter(p for y,p in rows[8:]))
        base=[db.execute("select prediction from charges where job=?",(f"S015-P-{i:03}",)).fetchone()[0] for i in range(100)]
        print(Counter(int(y==p)-int(y==q) for (y,p),q in zip(rows[8:],base)))
    print(db.execute("select status,count(*),sum(micro) from charges group by status").fetchall())


if __name__=="__main__":
    main(sys.argv[1:]==["--live"])
