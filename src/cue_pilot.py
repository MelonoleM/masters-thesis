"""S012. Send closed categories only, never free text."""
import random
import re
import statistics
import sys
from src import deepseek_smoke as api
from src.strategy_pilot import Examples, metrics, prompt
from src.window_vectors import data

CUES = {
    "greeting": "hi hello hey morning",
    "gratitude": "thank thanks appreciate grateful",
    "agreement": "yes yeah yep right exactly agree sure definitely",
    "negation": "no not never cannot nothing",
    "uncertainty": "maybe perhaps unsure guess confused",
    "distress": "sad upset depressed afraid nervous worried anxious stress stressed lonely scared hard difficult hurt bad terrible angry",
    "positive": "better good happy great glad hope nice wonderful",
    "advice": "should could try recommend suggest advice consider",
    "empathy": "sorry understand sounds imagine feel feelings",
    "experience": "also too similar same experienced",
    "contrast": "but however although",
    "plans": "will plan going want need",
    "self": "i me my myself",
    "other": "you your yourself",
    "social": "friends family parents partner friend mother father husband wife",
    "work-study": "work job school college university exam boss career",
}


def encode(history):
    result = []
    for role, text in history:
        if role not in ("seeker", "supporter"):
            raise ValueError("role")
        words = re.findall("[a-z]+", text.lower())
        tags = ["brief" if len(words) <= 5 else "medium" if len(words) <= 20 else "long"]
        if "?" in text:
            tags.append("question")
        tags.extend(tag for tag, cues in CUES.items() if set(words).intersection(cues.split()))
        result.append((role, " ".join(tags)))
    return result


def batches():
    a, b, _ = data()
    bank = Examples([(x, y) for _, _, x, y in a])
    for i, (dialog, _, x, y) in enumerate(random.Random(23).sample(b, 100)):
        groups = bank.groups(x)
        order = list(groups)
        for k in order[i%3:]+order[:i%3]:
            messages = prompt(encode(x), [(encode(h), z) for h, z in groups[k]])
            messages[0]["content"] += " Each utterance is represented by coarse lexical cues only."
            yield f"S012-{i:03}-{k}", k, dialog, y, messages


def main(live):
    run_jobs(live, list(batches()))


def run_jobs(live, jobs):
    if not api.LEDGER.is_file():
        raise RuntimeError("ledger missing")
    db = api.sqlite3.connect(api.LEDGER)
    client = api.http.client.HTTPSConnection("api.deepseek.com", timeout=45)
    results = {k: [] for k in ("E3", "E4", "E5")}
    for j, (job, k, dialog, y, messages) in enumerate(jobs):
        if live:
            key = api.os.environ["DEEPSEEK_API_KEY"]
            if api.date.today() != api.RATE_DATE:
                raise RuntimeError("recheck rates")
            if api.reserve(db, job):
                start = api.time.monotonic()
                body = api.json.dumps(dict(model=api.MODEL, messages=messages,
                    thinking={"type":"disabled"}, max_tokens=32, temperature=0, stream=False))
                client.request("POST", "/chat/completions", body,
                    {"Authorization":"Bearer "+key, "Content-Type":"application/json"})
                response = client.getresponse()
                if response.status != 200:
                    raise RuntimeError(response.status)
                reply = api.json.loads(response.read())
                api.settle(db, job, reply, round(1000*(api.time.monotonic()-start)))
                if j % 30 == 2:
                    print("completed", j+1, flush=True)
        row = db.execute("select prediction,ms,micro from charges where job=? and status!='pending'", (job,)).fetchone()
        if row:
            results[k].append((y, *row))
    client.close()
    print("jobs", len(jobs), "total micro", db.execute("select sum(micro) from charges").fetchone()[0])
    for k, rows in results.items():
        if rows:
            m = metrics([(y,p) for y,p,_,_ in rows])
            print(k,len(rows),m["accuracy"],m["macro_f1"],m["invalid"],statistics.median(r[2] for r in rows),sum(r[3] for r in rows))
    if all(len(rows)==100 for rows in results.values()):
        for k in ("E3","E4"):
            print("E5 vs",k, [sum((a[0]==a[1])-(b[0]==b[1])==d for a,b in zip(results["E5"],results[k])) for d in (1,-1)])


if __name__ == "__main__":
    main(sys.argv[1:] == ["--live"])
