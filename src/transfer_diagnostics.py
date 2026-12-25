"""Diagnostics use the S020 ledger only. Never log text or row identifiers."""
from math import comb
from src.transfer_check import ARMS, Counter, design, api, sqlite3, consensus


def exact(wins,losses):
    n=wins+losses
    return min(1.,2*sum(comb(n,i) for i in range(min(wins,losses)+1))/2**n)


def summary(db,rows):
    counts=Counter()
    errors=Counter()
    flips=Counter()
    detail=Counter()
    for i,(_,y,h,g) in enumerate(rows):
        def pred(k):
            return db.execute("select prediction from charges where job=? and status!='pending'",
                              (f"S020-{k}-{i:03}",)).fetchone()[0]
        b,r,m,n,z=map(pred,ARMS)
        v,use=consensus(g["R"])
        labels=[label for _,label in g["R"]]
        for k,t in zip(ARMS,(b,r,m,n,z)):
            if y==5:
                detail[k,"question_hit"]+=t==5
                detail[k,"question_to_reflect"]+=t==6
                detail[k,"correct_B_to_reflect"]+=b==5 and t==6
            detail[k,"reflect_all"]+=t==6
            detail[k,"reflect_hit"]+=t==6==y
        if y==b==5 and r==6:
            detail["bothMNorR","M agrees"]+=m==r
            detail["bothMNorR","N agrees"]+=n==r
            detail["bothMNorR","Z agrees"]+=z==r
            detail["bothMNorR","R examples contain 6"]+=6 in labels
        counts["stable"]+=b==z
        counts["repeat_correct"]+=b==z==y
        counts["joint_gain"]+=b==z!=y and r==y
        counts["joint_loss"]+=b==z==y and r!=y
        counts["gain"]+=b!=y==r
        counts["loss"]+=b==y!=r
        counts["gain_in_examples"]+=b!=y==r and r in labels
        counts["loss_in_examples"]+=b==y!=r and r in labels
        counts["loss_to_vote"]+=b==y!=r and r==v
        counts["gain_vs_both_matched"]+=m!=y and n!=y and r==y
        counts["loss_vs_both_matched"]+=m==n==y and r!=y
        counts["M_N_diff"]+=m!=n
        if b==y!=r:
            errors[y,r]+=1
        if (r==y)!=(b==y):
            flips[use,"gain" if r==y else "loss"]+=1
    print(detail)
    print(counts)
    print("McNemar R-B",exact(counts["gain"],counts["loss"]))
    print("gate flips",flips,"lost transitions",errors)
    print(db.execute("select substr(job,6,1),status,count(*),sum(micro),sum(tokens_in),sum(tokens_out) from charges where job like 'S020-%' group by 1,2").fetchall())


if __name__=="__main__":
    db=sqlite3.connect(api.LEDGER.as_uri()+"?mode=ro",uri=True)
    summary(db,design())
