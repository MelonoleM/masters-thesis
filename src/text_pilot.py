"""S013 natural-language windows. Send masked English windows only."""
import random
import re
import sys
from src.cue_pilot import api, data, Examples, prompt, run_jobs
from src.cue_bootstrap import main as bootstrap


from functools import lru_cache


@lru_cache
def local_rules():
    return api.json.loads((api.LEDGER.parent.parent/"S013"/"masks.json").read_text())


def mask(text, rules=None):
    if rules is None:
        rules = local_rules()
    text = re.sub(r"(?i)https?://\S+|www\.\S+|[\w.+-]*@[\w.-]+|(?:\d[ .()-]*){7,}", "[contact]", text)
    text = re.sub(r"(?i)\b\d+\s+(?:[a-z]+\s+){1,3}(?:street|road|avenue|lane|blvd)\b", "[address]", text)
    text = re.sub(rules[0], "[name]", text)
    text = re.sub(r"(?i)\b(my name is|my name's)\s+(?!\[)[a-z'-]+", r"\1 [name]", text)
    text = re.sub(rules[1], "[place]", text)
    return re.sub(r"(?i)\b(?:\d{1,2}(?=[ -]years?[ -]old)|(?<=i am )\d{2}|(?<=i'm )\d{2})\b", "[age]", text)


def clean(history):
    return [(role, mask(t)) for role,t in history]


def batches():
    a,b,_ = data()
    bank = Examples([(x,y) for _,_,x,y in a])
    for i,(dialog,_,x,y) in enumerate(random.Random(23).sample(b,100)):
        groups = bank.groups(x)
        order = list(groups)
        for k in order[i%3:]+order[:i%3]:
            messages = prompt(clean(x), [(clean(h),z) for h,z in groups[k]])
            yield f"S013-{i:03}-{k}", k, dialog, y, messages


if __name__ == "__main__":
    if sys.argv[1:] == ["--stats"]:
        bootstrap(batches)
    else:
        run_jobs(sys.argv[1:] == ["--live"], list(batches()))
