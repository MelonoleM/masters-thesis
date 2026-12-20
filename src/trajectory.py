"""Local S003 audit. Run python -m src.trajectory from repo root."""
import heapq
import math
import random
import re
import statistics as st
import zipfile
from collections import Counter, defaultdict
from src.first_pass import samples, read


def dictionary():
    with zipfile.ZipFile('data/raw/NRC-VAD-Lexicon-v2.1.zip') as z:
        lines=z.read(next(x for x in z.namelist() if '/unigrams-NRC' in x)).decode().splitlines()
    return {w.lower():(float(v),float(a)) for w,v,a,_ in (line.split('\t') for line in lines[1:] if line)}


def score(s,lex):
    words=re.findall('[a-z]+',s.lower())
    points=[]
    for i in range(max(1,len(words)-9)):
        w=words[i:i+10]
        hits=[lex[t] for t in w if t in lex]
        if hits and len(hits)*5>=len(w):
            points.append(tuple(map(st.fmean,zip(*hits))))
    if points:
        return tuple(round(st.fmean(c),10) for c in zip(*points))


def ranks(values):
    ordered = sorted(values)
    centered = [ordered.index(x) + (ordered.count(x)-len(values))/2 for x in values]
    norm = math.hypot(*centered)
    if norm:
        return [x/norm for x in centered]


def trajectory(points, length):
    tail = points[-length:]
    if len(tail) == length and all(tail):
        axes = list(map(ranks, zip(*tail)))
        if all(axes):
            return axes


def cases(rows, lex):
    for group, row in enumerate(rows):
        history = row['dialog']
        points = {}
        for i, msg in enumerate(history):
            if msg['speaker'] == 'seeker':
                points[i] = score(msg['content'], lex)
            if i-1 not in points or msg['speaker'] != 'supporter':
                continue
            words = tuple(re.findall('[a-z]+', ' '.join(
                m['content'] for m in history[max(0,i-4):i]).lower()))
            label = msg['annotation'].get('strategy')
            if words and label:
                tracks = [trajectory([points[j] for j in range(i-w,i) if j in points], k)
                          for w,k in [(8,3),(12,5)]]
                yield words, label, group, tracks


def retrieve(train, dev):
    avg = st.mean(len(x) for x,*_ in train)
    index = defaultdict(list)
    for i,(x,*_) in enumerate(train):
        for word,f in Counter(x).items():
            index[word].append((i,2.2*f/(f+1.2*(.25+.75*len(x)/avg))))
    for x,*_ in dev:
        scores = [0.0]*len(train)
        for word in dict.fromkeys(x):
            posts = index.get(word, ())
            idf = math.log((len(train)+1)/(len(posts)+.5))
            for i,f in posts:
                scores[i] += idf*f
        yield heapq.nlargest(20,range(len(train)),key=scores.__getitem__)


def similarity(a,b):
    v,h = [round(math.fsum(i*j for i,j in zip(x,y)),12) for x,y in zip(a,b)]
    return tuple(round(t,10) for t in
                 (math.hypot(v,h)/math.sqrt(2),(abs(v)+abs(h))/2,(v+h)/2)), v<0 and h<0


def compare(train, dev, pools, axis):
    stats = Counter()
    outputs = defaultdict(list)
    for (_,gold,g,tracks), pool in zip(dev,pools,strict=True):
        q = tracks[axis]
        sims = {i:similarity(q,train[i][3][axis]) for i in pool
                if q and train[i][3][axis]}
        picks = dict.fromkeys(['BM25','valid','ETC','abs','signed','two'],pool[:5])
        if len(sims)>=6:
            stats['used'] += 1
            picks['valid'] = list(sims)[:5]
            for j,name in enumerate(['ETC','abs','signed']):
                order = sorted(sims,key=lambda i:sims[i][0][j],reverse=True)
                picks[name] = order[:5]
                stats[name+' tie'] += sims[order[4]][0][j]==sims[order[5]][0][j]
                neg = sum(sims[i][1] for i in order[:5])
                stats[name+' neg'] += neg
                stats[name+' any'] += neg>0
                if j==0:
                    picks['two'] = sorted(order[:10],key=pool.index)[:5]
            for name in ['ETC','abs']:
                stats[name+' changed'] += set(picks[name])!=set(picks['signed'])
        else:
            stats['few' if q else 'invalid'] += 1
        for name,ids in picks.items():
            labels = [train[i][1] for i in ids]
            pred = Counter(labels).most_common(1)[0][0]
            outputs[name].append((g,gold,pred,gold in labels))
    print('diagnostics',stats)
    return outputs


def report(outputs, labels):
    groups = sorted(set(row[0] for row in outputs['BM25']))
    rng = random.Random(42)
    draws = [rng.choices(groups,k=len(groups)) for _ in range(1000)]
    results = {}
    print(labels)
    for name,rows in outputs.items():
        counts = defaultdict(Counter)
        for g,y,p,_ in rows:
            counts[g][y] += 1
            counts[g][p] += 1
            if y==p:
                counts[g][y,y] += 2
        def macro(sample):
            return st.mean(sum(counts[g][c,c] for g in sample)/
                           max(1,sum(counts[g][c] for g in sample)) for c in labels)
        results[name] = [macro(draw) for draw in draws]
        recall = [round(sum(y==p==c for _,y,p,_ in rows)/max(1,sum(y==c for _,y,_,_ in rows)),3)
                  for c in labels]
        print(name,round(macro(groups),5),round(st.mean(y==p for _,y,p,_ in rows),5),
              round(st.mean(hit for *_,hit in rows),5),recall)
    for a,b in [('ETC','BM25'),('signed','BM25'),('signed','ETC'),('signed','abs'),('signed','valid')]:
        diff = sorted(x-y for x,y in zip(results[a],results[b]))
        print(a,b,round(diff[24],5),round(diff[974],5))


if __name__ == '__main__':
    rows = read('ESConv')
    random.Random(42).shuffle(rows)
    lex = dictionary()
    train = list(cases(rows[:1040],lex))
    assert [(x,y) for x,y,*_ in train]==list(samples(rows[:1040]))
    seen = {x for x,*_ in train}
    dev = [r for r in cases(rows[1040:1170],lex) if r[0] not in seen]
    assert (len(train),len(dev))==(11714,1445)
    pools = list(retrieve(train,dev))
    for axis in (0,1):
        report(compare(train,dev,pools,axis),sorted({r[1] for r in train}))
