"""Bronze: load the files whose content changed, and only those.

A file is known by its path and the SHA-256 of its bytes. New or changed: its old rows are deleted and the new
ones inserted. Gone from the source: its rows are deleted. Unchanged: not even parsed. Each batch is one
transaction, so a run that is killed leaves whole files behind it, never half of one.
"""
import json
import os

import pandas as pd

from . import reader

TABLES = {
    "competition": ["competitions"],
    "season": ["season_matches", "season_standings", "season_players", "season_shots"],
    "match": ["match_headers", "match_shots", "match_goals", "match_lineups", "match_passes"],
}
PASS_KEYS = ["team", "player", "recv", "min", "sec", "x", "y", "ex", "ey", "ok", "key", "assist", "cross", "through", "prog"]
HEADER_SKIPS = ("shots", "goals", "passes", "lineups", "heat", "dribbles", "saves")


def _js(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def rows_of(src, text):
    """{bronze table: [rows]} of one file."""
    if src.kind == "competition":
        return {"competitions": [(src.path, src.competition, 0, text)]}
    if src.kind == "season":
        s = reader.parse_season(text)
        parts = {"season_matches": s["data"].get("matches") or [], "season_standings": s["data"].get("standings") or [],
                 "season_players": s["players"], "season_shots": s["shots"]}
        return {t: [(src.path, src.competition, s["season"], i, _js(r)) for i, r in enumerate(rs)]
                for t, rs in parts.items()}
    m = reader.parse_match(text)
    mid = os.path.splitext(os.path.basename(src.path))[0]
    head = (src.path, src.competition, mid)
    line = [dict(p, team=side, starter=group == "starters")
            for side in ("home", "away") for group in ("starters", "subs")
            for p in ((m.get("lineups") or {}).get(side) or {}).get(group) or []]
    return {
        "match_headers": [head + (0, _js({k: v for k, v in m.items() if k not in HEADER_SKIPS}))],
        "match_shots": [head + (i, _js(r)) for i, r in enumerate(m.get("shots") or [])],
        "match_goals": [head + (i, _js(r)) for i, r in enumerate(m.get("goals") or [])],
        "match_lineups": [head + (i, _js(r)) for i, r in enumerate(line)],
        "match_passes": [head + (i,) + tuple(r.get(k) for k in PASS_KEYS) for i, r in enumerate(m.get("passes") or [])],
    }


def _insert(con, table, rows):
    if not rows:
        return
    cols = [r[0] for r in con.execute(f"DESCRIBE bronze.{table}").fetchall()]
    frame = pd.DataFrame(rows, columns=cols)                                      # noqa: F841  (read by DuckDB below)
    con.execute(f"INSERT INTO bronze.{table} SELECT * FROM frame")


def _delete(con, kind, paths):
    if not paths:
        return
    gone = pd.DataFrame({"path": list(paths)})                                    # noqa: F841
    for table in TABLES[kind] + ["source_files"]:
        con.execute(f"DELETE FROM bronze.{table} WHERE path IN (SELECT path FROM gone)")


def load(con, root, run_id, now, competitions=None, batch=250):
    """Bring bronze level with the files. Returns the counts for the run report."""
    known = dict(con.execute("SELECT path, sha256 FROM bronze.source_files").fetchall())
    files = reader.discover(root, competitions)
    stats = {"files": len(files), "new": 0, "changed": 0, "unchanged": 0, "removed": 0, "bytes": 0}

    seen = {f.path for f in files}
    for kind in TABLES:
        gone = [p for p, k in con.execute("SELECT path, kind FROM bronze.source_files").fetchall() if k == kind and p not in seen]
        if gone:
            _delete(con, kind, gone)
            stats["removed"] += len(gone)

    todo = []
    for f in files:
        with open(f.full, "rb") as fh:
            digest = reader.sha256(fh.read())
        stats["bytes"] += os.path.getsize(f.full)
        if known.get(f.path) == digest:
            stats["unchanged"] += 1
        else:
            stats["changed" if f.path in known else "new"] += 1
            todo.append(f)

    for kind in TABLES:
        group = [f for f in todo if f.kind == kind]
        for i in range(0, len(group), batch):
            part, tables, stamps = group[i:i + batch], {}, []
            for f in part:
                with open(f.full, "rb") as fh:
                    data = fh.read()
                stamps.append((f.path, f.kind, f.competition, reader.sha256(data), len(data), now, run_id))
                for table, rows in rows_of(f, data.decode("utf-8")).items():
                    tables.setdefault(table, []).extend(rows)
            con.execute("BEGIN")
            try:
                _delete(con, kind, [f.path for f in part if f.path in known])
                for table, rows in tables.items():
                    _insert(con, table, rows)
                _insert(con, "source_files", stamps)
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise
    return stats
