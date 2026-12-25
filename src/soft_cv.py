"""S027. Offline retrieval with training-fold confusion estimates only."""
from collections import Counter, defaultdict
from contextlib import closing
from functools import lru_cache
import math
from random import Random
import sqlite3
from statistics import mean

from src.contextual_tags import recognize
from src.group_cv import api, describe, parts, train_rows
from src.history_tags import history_keys
from src.strategy_suffix import labels, Pool, suffix, vote, words

ARMS = ("T","P","H","W","S","FH","F","D")
CLASSES = range(1,9)


class Calibration:
    """Train on unique recognized messages from the four candidate folds."""
    def __init__(self, training_keys, old, context, reference):
        self.by_c = defaultdict(Counter)
        self.by_pair = defaultdict(Counter)
        for key in sorted(set(training_keys)):
            y = reference[key]
            self.by_c[context[key]][y] += 1
            self.by_pair[old[key],context[key]][y] += 1

    def distribution(self, p, c):
        marginal = self.by_c.get(c,Counter())
        joint = self.by_pair.get((p,c),Counter())
        m, n = sum(marginal.values())+8, sum(joint.values())+16
        return tuple((joint[k]+16*(marginal[k]+1)/m)/n for k in CLASSES)


def training_keys(old, fold):
    return [k for k in old if k[0]%5 != fold]


def recency_weights(size):
    if not 1 <= size <= 4:
        raise ValueError("invalid path")
    values = [0.5**j for j in range(size)]
    return [x/sum(values) for x in values]


def scoring(p, c, distributions):
    """Inputs in chronological order. Candidate values are historical labels."""
    if not len(p)==len(c)==len(distributions):
        raise ValueError("length mismatch")
    w = recency_weights(len(p))
    rev = list(reversed(distributions))
    relative = [tuple(x/max(q) for x in q) for q in rev]
    alpha = sum(t*(8*max(q)-1)/7 for t,q in zip(w,rev))

    @lru_cache(maxsize=None)
    def features(path):
        soft = sum(t*q[y-1] for t,q,y in zip(w,relative,reversed(path)))
        hard = sum(t for t,x,y in zip(w,reversed(c),reversed(path)) if x==y)
        return suffix(p,path),suffix(c,path),hard,soft

    return features,alpha


def rank(pool,h,p,c,distributions):
    features,alpha = scoring(p,c,distributions)
    q = words(h)
    scores = [0.0]*len(pool.docs)
    for word in dict.fromkeys(q):
        posts = pool.index.get(word,())
        idf = math.log((len(scores)+1)/(len(posts)+.5))
        for i,f in posts:
            scores[i] += idf*f
    # Python sort is stable, so ties resolve by BM25 and then training order.
    order = sorted((i for i,k in enumerate(pool.keys) if k!=q),
                   key=scores.__getitem__,reverse=True)
    if len(order)<5:
        raise ValueError("candidate shortage")
    norm = scores[order[0]] or 1.0
    values = {}
    for i in order:
        a,b,w,s = features(pool.paths[i])
        text = scores[i]/norm
        values[i] = (a,b,w,s,(b/len(c)+text)/2,(s+text)/2,alpha*s+(1-alpha)*text)
    picks = {"T":order[:5]}
    for j,k in enumerate(ARMS[1:]):
        picks[k] = sorted(order,key=lambda i:values[i][j],reverse=True)[:5]
    return picks,alpha


def select(data,rows,old,context):
    reference = labels(data)
    records = {}
    reliability = {}
    for fold,train,valid in parts(data,rows):
        pool = Pool(train)
        if len(train)!=832 or len(pool.docs)+len(valid)!=2476:
            raise ValueError("unexpected split")
        keys = training_keys(old,fold)
        cal = Calibration(keys,old,context,reference)
        estimates = {k:cal.distribution(old[k],context[k]) for k in old if k[0]%5==fold}
        if set(keys) & estimates.keys():
            raise ValueError("calibration overlap")
        for d,i,h,_ in valid:
            kk = history_keys((d,i,h,None))
            if any(j!=d or t>=i or t<i-4 for j,t in kk):
                raise ValueError("lookahead")
            p = tuple(old[k] for k in kk)
            c = tuple(context[k] for k in kk)
            picks,weight = rank(pool,h,p,c,[estimates[k] for k in kk])
            # Only after ranking, consult the training labels of retrieved targets.
            ranked = {arm:[pool.docs[j][1] for j in indices] for arm,indices in picks.items()}
            records[d,i] = (ranked,weight,picks["D"]==picks["F"])
        for k,q in estimates.items():
            best = q.index(max(q))+1
            reliability[k] = (max(q),best==reference[k],context[k]==reference[k])
        print("fold",fold+1,"calibration",len(keys),"queries",len(valid),flush=True)
    if set(reliability)!=set(old) or len(records)!=len(rows):
        raise ValueError("incomplete")
    return records,reliability


def contrast(rows,preds,a,b):
    groups = defaultdict(list)
    for d,i,_,y in rows:
        groups[d].append(int(preds[d,i][a]==y)-int(preds[d,i][b]==y))
    blocks = [(sum(g),len(g)) for g in groups.values()]
    rng = Random(512)
    samples = []
    for _ in range(5000):
        x,n = map(sum,zip(*rng.choices(blocks,k=len(blocks))))
        samples.append(100*x/n)
    samples.sort()
    gain = sum(g.count(1) for g in groups.values())
    loss = sum(g.count(-1) for g in groups.values())
    return [gain,loss,round(100*(gain-loss)/len(rows),4),
            *[round(samples[j],4) for j in (125,4874,41,4958)]]


def breakdown(rows,records,reliability):
    # Exploratory: does higher path confidence imply a larger gain over text?
    obs = []
    conditional = {key:{k:vote(v) for k,v in group.items()} for key,(group,_,_) in records.items()}
    for d,i,h,y in rows:
        picks,weight,_ = records[d,i]
        kk = history_keys((d,i,h,None))
        correct = [int(vote(picks[a])==y) for a in "TSFD"]
        obs.append((weight,all(reliability[k][1] for k in kk),*correct))
    for low,high in [(0,.45),(.45,.55),(.55,1)]:
        block = [r[1:] for r in obs if low<=r[0]<high]
        print("weight band",low,len(block),"exact MAP, T S F D",list(map(sum,zip(*block))))
        subset = [r for r in rows if low<=records[r[:2]][1]<high]
        if subset:
            print("D-T in stratum",contrast(subset,conditional,"D","T"))
    for a,b in [("D","F"),("S","T"),("D","T")]:
        print("votes differ",a,b,sum(vote(x[a])!=vote(x[b]) for x,_,_ in records.values()))


def report(data,rows,records,reliability):
    breakdown(rows,records,reliability)
    preds = {}
    for key,(ranked,_,_) in records.items():
        preds[key] = {k:vote(v) for k,v in ranked.items()}
        preds[key].update({"first"+k:Counter(v).most_common(1)[0][0] for k,v in ranked.items()})
    if [describe(rows,preds,k)[0] for k in ("T","P","H")]!=[573,586,579]:
        raise ValueError("failed to reproduce controls")
    print("folds",ARMS)
    for fold,_,valid in parts(data,rows):
        print(fold+1,[describe(valid,preds,k)[0] for k in ARMS])
    print("hits, acc, macro, equal; first-tie; hit@1,hit@5,mrr,ties")
    for k in ARMS:
        ranks = []
        ties = 0
        for d,i,h,y in rows:
            five = records[d,i][0][k]
            ranks.append(five.index(y)+1 if y in five else 0)
            freqs = list(Counter(five).values())
            ties += freqs.count(max(freqs))>1
        print(k,describe(rows,preds,k),describe(rows,preds,"first"+k),
              ranks.count(1),sum(bool(r) for r in ranks),
              round(mean(1/r if r else 0 for r in ranks),5),ties)
    print("differences: gain,loss,delta,95 and 98.33 intervals")
    for a,b in [("S","T"),("F","T"),("D","T"),("S","H"),("F","H"),("D","H"),
                ("S","W"),("F","S"),("D","F"),("FH","T"),("F","FH")]:
        print(a,b,contrast(rows,preds,a,b),flush=True)
    for k in "SFD":
        print("by rank",k,contrast(rows,preds,"first"+k,"firstT"))
    for low,high in [(0,0.4),(0.4,0.6),(0.6,0.8),(0.8,1.01)]:
        group = [v for v in reliability.values() if low<=v[0]<high]
        if group:
            print("confidence",low,len(group),[round(mean(g),4) for g in zip(*group)])
    print("weights",min(v[1] for v in records.values()),mean(v[1] for v in records.values()),
          max(v[1] for v in records.values()),"same D/F",sum(v[2] for v in records.values()))


if __name__=="__main__":
    data,rows = train_rows()
    with closing(sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)) as db:
        old,context = recognize(db,data,rows)
    report(data,rows,*select(data,rows,old,context))
