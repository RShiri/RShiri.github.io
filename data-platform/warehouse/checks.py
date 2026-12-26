"""Data-quality checks. A check is a SELECT that returns the rows that break a rule; no rows is a pass.

severity error   the warehouse itself would be wrong. Any row fails the run (exit code 1).
severity warn    the source says something odd. The rows were looked at, explained in `finding`, and counted in
                 `known`. The same number again is a known finding; more than that fails the run, because the
                 new rows are ones nobody has looked at.
"""
import os
import time

from .models import SQL, header


def read_checks(folder=None):
    folder = folder or os.path.join(SQL, "checks")
    out = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".sql"):
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                sql = fh.read().strip().rstrip(";")
            h = header(sql)
            if h.get("severity") not in ("error", "warn"):
                raise ValueError(f"{name}: severity must be error or warn")
            out.append({"check": name[:-4], "title": h["title"], "kind": h["kind"], "severity": h["severity"],
                        "known": int(h.get("known", 0)), "finding": h.get("finding", ""), "sql": sql})
    return out


def status(severity, rows, known):
    if rows == 0:
        return "pass"
    return "known finding" if severity == "warn" and rows <= known else "fail"


def run(con, checks, sample=5):
    out = []
    for c in checks:
        t = time.perf_counter()
        cur = con.execute(c["sql"])
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        if "\nORDER BY" not in c["sql"]:
            rows.sort(key=repr)                        # the same rows in the same order every run, so the report's diff is real
        s = status(c["severity"], len(rows), c["known"])
        out.append({"check": c["check"], "title": c["title"], "kind": c["kind"], "severity": c["severity"], "status": s,
                    "rows": len(rows), "known": c["known"], "finding": c["finding"] if rows else "",
                    "seconds": round(time.perf_counter() - t, 3),
                    "columns": cols if rows else [], "sample": [list(r) for r in rows[:sample]]})
    return out
