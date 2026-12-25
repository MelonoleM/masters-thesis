"""Secondary S030 check on the already explored S022 development dialogues."""
from src.predictability import estimate, positions, summary, words
from src.unified_dev import api, paired, read_split
from contextlib import closing
from random import Random
import sqlite3


def main():
    data = list(read_split("D001"))
    Random(42).shuffle(data)
    data = data[:1170]
    positions_all = list(positions(data))
    with closing(sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)) as db:
        for role,study in [("seeker","S021"),("supporter","S022")]:
            rows=[r for r in positions_all if r[2][-1][0]==role]
            train=[r for r in rows if r[0]<1040]
            valid=[r for r in rows if r[0]>=1040]
            prior=paired(db,study,valid)
            seen={words(r[2]) for r in train}
            fit=estimate(data,train,valid,5)
            out=[(d,i,y-1,words(h) in seen,{k:v[j] for k,v in fit.items()})
                 for j,(d,i,h,y) in enumerate(valid)]
            summary(out,"dev "+role,False)
            print("existing B/R",sum(b==y for _,y,r,b in prior),sum(r==y for _,y,r,b in prior))
            for name,sub in [("first 3",[r for r in out if r[1]<4]),
                             ("4 to 7",[r for r in out if 4<=r[1]<8]),
                             ("at least 8",[r for r in out if r[1]>=8])]:
                print(name,len(sub),sum(x[-1]["X"].argmax()==x[2] for x in sub))


if __name__=="__main__":
    main()
