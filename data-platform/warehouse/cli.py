"""Run the warehouse: load what changed, build what depends on it, check the result, write the run report.

    python run.py --source ../RSoccer

Exit code 0: built, and every check passed or found only what was known. 1: a check failed. 2: the run broke.
"""
import argparse
import datetime
import decimal
import json
import os
import subprocess
import sys
import time

import duckdb

from . import checks, load, models, questions

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)


def source_version(root):
    """The last commit that changed the data, when the source is a git clone. Which data was this? is the first
    question of any bug, and commits to the site's code do not answer it."""
    try:
        out = subprocess.run(["git", "-C", root, "log", "-1", "--format=%h %cs", "--",
                              "leagues", ":(glob)*/data/*", ":(glob)*/matches_detail/*"], capture_output=True, text=True)
        return out.stdout.strip() or None
    except OSError:
        return None


def plain(o):
    if isinstance(o, (datetime.date, datetime.datetime)):
        return o.isoformat()
    if isinstance(o, decimal.Decimal):
        return float(o)
    raise TypeError(type(o).__name__)


def write(folder, name, data):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1, default=plain)
        fh.write("\n")


def history(folder, line, keep=10):
    """The last runs, newest first, so the page can show a first load next to a run that had little to do."""
    path = os.path.join(folder, "history.json")
    old = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            old = json.load(fh)
    write(folder, "history.json", [line] + old[:keep - 1])


def run(source, db, out=None, full=False, competitions=None, version=None, log=print):
    started, t0 = utc_now(), time.perf_counter()
    run_id = started.strftime("%Y%m%dT%H%M%SZ")
    if full and os.path.exists(db):
        os.remove(db)
    con = duckdb.connect(db)
    try:
        with open(os.path.join(models.SQL, "bronze", "tables.sql"), encoding="utf-8") as fh:
            con.execute(fh.read())
        files = load.load(con, source, run_id, started, competitions)
        t1 = time.perf_counter()
        log(f"bronze   {files['new']} new, {files['changed']} changed, {files['unchanged']} unchanged, {files['removed']} removed "
            f"of {files['files']} files  ({t1 - t0:.1f}s)")

        specs = models.read_models()
        built = models.build(con, specs, started)
        t2 = time.perf_counter()
        n = sum(b["status"] == "built" for b in built)
        log(f"models   {n} built, {len(built) - n} unchanged  ({t2 - t1:.1f}s)")

        results = checks.run(con, checks.read_checks())
        t3 = time.perf_counter()
        tally = {s: sum(r["status"] == s for r in results) for s in ("pass", "known finding", "fail")}
        log(f"checks   {tally['pass']} pass, {tally['known finding']} known findings, {tally['fail']} fail  ({t3 - t2:.1f}s)")
        for r in results:
            if r["status"] == "fail":
                log(f"  FAIL {r['check']}: {r['rows']} rows, {r['known']} known. First: {r['sample'][0]}")

        summary = {"run_id": run_id, "started_utc": started, "source": version or source_version(source), "files": files,
                   "models_built": n, "models_unchanged": len(built) - n, "checks": tally,
                   "seconds": {"load": round(t1 - t0, 1), "models": round(t2 - t1, 1), "checks": round(t3 - t2, 1),
                               "total": round(t3 - t0, 1)}}
        if out:
            cur = con.execute("SELECT * FROM gold.collection_summary ORDER BY shots DESC")
            cols = [d[0] for d in cur.description]
            per = [dict(zip(cols, r)) for r in cur.fetchall()]
            names = dict(con.execute("SELECT competition, name FROM silver.competitions").fetchall())
            for p in per:
                p["name"], p["xg"] = names[p["competition"]], round(p["xg"], 1)
            total = {k: sum(p[k] for p in per) for k in ("fixtures", "matches_played", "matches_with_events", "awarded",
                                                         "appearances", "shots", "goals", "own_goals", "passes")}
            # players and clubs play in more than one competition: count them once
            total["players"] = con.execute("SELECT count(*) FROM silver.players").fetchone()[0]
            total["clubs"] = con.execute("SELECT count(*) FROM silver.teams").fetchone()[0]
            seconds = dict(con.execute("SELECT model, seconds FROM meta.model_state").fetchall())
            bronze = [(t, con.execute(f"SELECT count(*) FROM bronze.{t}").fetchone()[0])
                      for tables in load.TABLES.values() for t in tables]
            write(out, "run.json", {**summary, "duckdb": duckdb.__version__, "python": sys.version.split()[0],
                                    "bronze": [{"table": f"bronze.{t}", "rows": r} for t, r in bronze],
                                    "models": [{**b, "seconds": seconds[b["model"]], "description": specs[b["model"]].description,
                                                "grain": specs[b["model"]].grain, "inputs": specs[b["model"]].inputs}
                                               for b in built]})
            write(out, "counts.json", {"as_of": max(p["last_match"] for p in per), "total": total, "competitions": per})
            write(out, "checks.json", results)
            write(out, "questions.json", questions.run(con, questions.read_questions()))
            history(out, summary)
        log(f"done     {run_id}  ({time.perf_counter() - t0:.1f}s)")
        return summary, results
    finally:
        con.close()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", required=True, help="a clone of github.com/RShiri/RSoccer (only read)")
    p.add_argument("--db", default=os.path.join(HERE, "warehouse.duckdb"))
    p.add_argument("--out", default=os.path.join(HERE, "out"), help="where the page's JSON goes")
    p.add_argument("--no-out", action="store_true", help="build and check, write no JSON")
    p.add_argument("--full", action="store_true", help="start from an empty database")
    p.add_argument("--competitions", nargs="*", help="only these keys, e.g. laliga ucl")
    p.add_argument("--source-version", help="a label for the source when it is not a git clone")
    a = p.parse_args(argv)
    try:
        summary, _ = run(a.source, a.db, None if a.no_out else a.out, a.full, a.competitions, a.source_version)
    except (OSError, ValueError, RuntimeError, duckdb.Error) as e:
        print(f"the run stopped: {e}", file=sys.stderr)
        return 2
    return 1 if summary["checks"]["fail"] else 0
