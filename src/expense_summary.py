"""Reconcile user-confirmed aggregate spending and later peak-rate estimates."""
from decimal import Decimal
import sqlite3
from src.deepseek_smoke import LEDGER

CUTOFF = 3775
PAID = Decimal("3.62")


def summary(db):
    with db:
        db.execute("begin")
        baseline=db.execute("select count(*),sum(micro) from charges where rowid<=? and status!='pending'",(CUTOFF,)).fetchone()
        if baseline!=(CUTOFF,6015949):
            raise ValueError("ledger does not match confirmed checkpoint")
        n,micro=db.execute("select count(*),coalesce(sum(micro),0) from charges where rowid>? and status!='pending'",(CUTOFF,)).fetchone()
        pending=db.execute("select count(*) from charges where status='pending'").fetchone()[0]
    return n,Decimal(micro)/1000000,pending


if __name__=="__main__":
    db=sqlite3.connect(LEDGER.as_uri()+"?mode=ro",uri=True)
    n,estimated,pending=summary(db)
    print("confirmed",CUTOFF,PAID,"later settled",n,"estimated",estimated,"pending",pending)
    if not pending:
        print("combined estimate CNY",PAID+estimated)
