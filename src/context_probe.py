"""S017: history-only prediction. Never persist prompt or reasoning text."""
from datetime import date
from statistics import median
from src.frozen_format import fresh, frozen, samples, interval, score, api, NAMES, random, json, sys
from src.window_vectors import read_split

DETAIL = [
    "Encourage, reassure or recognize strengths, motivation and ability. Example: You showed real courage by speaking up.",
    "Give useful facts, opinions, resources or answers. Example: The college offers free tutoring on weekdays.",
    "Social pleasantries including greetings, thanks and farewells, or support outside the other seven types. Example: You're welcome, take care!",
    "Gently propose a change or action without imposing it. Example: Perhaps you could ask for a quieter desk?",
    "Ask about the problem to help articulate it, openly or to clarify details. Example: What happened when you spoke with them?",
    "Describe the seeker's emotional state. Example: It sounds like you feel left out.",
    "Concisely rephrase the seeker's account to clarify the situation. Example: So your shifts overlap with your classes.",
    "Share a similar personal experience or shared feeling to show empathy. Example: I felt that way when I moved too."
]


def messages(h, definitions_only=False):
    m=frozen(h,True)
    lines=m[0]["content"].splitlines()
    for k,label in enumerate(NAMES):
        pos,=[j for j,line in enumerate(lines) if line.startswith(label+":")]
        lines[pos]=label+": "+(DETAIL[k].split(" Example:")[0] if definitions_only else DETAIL[k])
    m[0]["content"]="\n".join(lines)
    return m


def cases():
    rows=list(read_split("D001"))
    random.Random(42).shuffle(rows)
    for stop,j,h,y in fresh(samples()):
        history=[(m["speaker"],m["content"]) for m in rows[1040+j]["dialog"][:stop]]
        if history[-4:]!=h or history[-1][0]!="seeker":
            raise ValueError("history mismatch")
        yield j,y,h,history


def request(db,client,job,h,think,thinking_limit=2048):
    key=api.os.environ["DEEPSEEK_API_KEY"]
    if api.date.today()!=date(2026,12,24):
        raise RuntimeError("verify tariff")
    limit=thinking_limit if think else 32
    payload=dict(model=api.MODEL,messages=messages(h,job.startswith("S017-E-")),max_tokens=limit,stream=False,
                 thinking={"type":"enabled" if think else "disabled"})
    if not think:
        payload["temperature"]=0
    if not api.reserve(db,job,limit=limit):
        return
    start=api.time.monotonic()
    client.request("POST","/chat/completions",json.dumps(payload),
                   {"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    r=client.getresponse()
    if r.status!=200:
        raise RuntimeError(r.status)
    reply=json.loads(r.read())
    ms=round(1000*(api.time.monotonic()-start))
    c=reply["choices"][0]
    raw=(c["message"].get("content") or "").strip()
    reasoning=bool(c["message"].get("reasoning_content"))
    c["message"]["content"]=str(NAMES.index(raw)+1) if raw in NAMES else ""
    db.execute("insert into audit15 values(?,?,?,?)",(job,reply["model"],reasoning,c["finish_reason"]))
    api.settle(db,job,reply,ms,limit=limit)
    if reply["model"]!=api.MODEL or reasoning!=think:
        raise RuntimeError("model/mode mismatch")


def main(live, short_only=False):
    if not api.LEDGER.is_file():
        raise RuntimeError("ledger missing")
    db=api.sqlite3.connect(api.LEDGER)
    client=api.http.client.HTTPSConnection("api.deepseek.com",timeout=120)
    rows=list(cases())
    print(len(rows),sum(h!=full for _,_,h,full in rows))
    results={k:[] for k in "ABCD"}
    for i,(d,y,h,full) in enumerate(rows):
        order="BCD"
        for k in "A"+order[i%3:]+order[:i%3]:
            job=f"S016-1-FN-{i:03}" if k=="A" else f"S017-{k}-{i:03}"
            if live and k!="A" and (not short_only or k=="B"):
                request(db,client,job,h if k=="B" else full,k=="D")
            r=db.execute("select prediction,ms,micro from charges where job=? and status!='pending'",(job,)).fetchone()
            if r:
                results[k].append((d,y,*r))
        if live and i%10==0:
            print("windows",i+1,flush=True)
    client.close()
    for k,v in results.items():
        if len(v)==61:
            print(k,score([(r[1],r[2]) for r in v]),sum(r[2] is None for r in v),median(r[3] for r in v),sum(r[4] for r in v))
    for a,b in zip("ABC","BCD"):
        pairs=[(d,y,p,q) for (d,y,p,*_),(_,_,q,*_) in zip(results[b],results[a])]
        if len(pairs)==61:
            print(b,a,interval(pairs),sum(p==y!=q for d,y,p,q in pairs),sum(q==y!=p for d,y,p,q in pairs))
            if b=="C":
                for changed in (True,False):
                    sub=[x for x,r in zip(pairs,rows) if (r[2]!=r[3])==changed]
                    print("expanded",changed,sum(y==q for d,y,p,q in sub),sum(y==p for d,y,p,q in sub))
    print(db.execute("select status,count(*),sum(micro) from charges group by status").fetchall())


if __name__=="__main__":
    main(sys.argv[1:] in (["--live"],["--short"]), sys.argv[1:]==["--short"])
