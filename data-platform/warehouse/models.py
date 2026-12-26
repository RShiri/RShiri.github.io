"""The SQL models: read them, order them by what they read, build only what changed.

A model is one SELECT in sql/<layer>/<name>.sql and becomes the table <layer>.<name>. Its inputs are the tables
its SQL names, so there is no list to keep by hand. Its fingerprint is a hash of its own SQL and of its inputs'
fingerprints; when that is the one saved at the last build, nothing upstream moved and the model is skipped.
"""
import graphlib
import hashlib
import os
import re
import time
from dataclasses import dataclass, field

SQL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sql")
LAYERS = ("silver", "gold")
REFERENCE = re.compile(r"\b(bronze|silver|gold)\.([a-z_]+)\b")
HEADER = re.compile(r"^-- ([a-z]+): (.*)$", re.M)


@dataclass(frozen=True)
class Model:
    name: str                 # silver.shots
    sql: str
    description: str = ""
    grain: str = ""
    inputs: tuple = field(default=())

    @property
    def layer(self):
        return self.name.split(".")[0]


def header(sql):
    """The `-- key: value` lines at the top of a file."""
    return dict(HEADER.findall(sql))


def references(sql):
    """The warehouse tables a statement reads, comments left out."""
    return tuple(sorted({".".join(m) for m in REFERENCE.findall(re.sub(r"--[^\n]*", "", sql))}))


def read_models(folder=SQL):
    out = {}
    for layer in LAYERS:
        path = os.path.join(folder, layer)
        for name in sorted(os.listdir(path)) if os.path.isdir(path) else []:
            if name.endswith(".sql"):
                with open(os.path.join(path, name), encoding="utf-8") as fh:
                    sql = fh.read().strip().rstrip(";")
                h = header(sql)
                full = f"{layer}.{name[:-4]}"
                out[full] = Model(full, sql, h.get("description", ""), h.get("grain", ""),
                                  tuple(r for r in references(sql) if r != full))
    return out


def ordered(models):
    """Inputs before the models that read them. An unknown input or a circle is an error, not a surprise later."""
    for m in models.values():
        for ref in m.inputs:
            if not ref.startswith("bronze.") and ref not in models:
                raise ValueError(f"{m.name} reads {ref}, which no file builds")
            if m.layer == "silver" and ref.startswith("gold."):
                raise ValueError(f"{m.name} is silver and reads {ref}: a layer may only read the ones below it")
    graph = {m.name: [r for r in m.inputs if r in models] for m in models.values()}
    try:
        return [models[n] for n in graphlib.TopologicalSorter(graph).static_order()]
    except graphlib.CycleError as e:
        raise ValueError("the models read each other in a circle: " + " > ".join(e.args[1])) from e


def bronze_fingerprints(con):
    """One hash per bronze table, from the content hashes of the files that fill it."""
    from .load import TABLES
    out = {"bronze.source_files": ""}
    for kind, tables in TABLES.items():
        h = hashlib.sha256()
        for path, digest in con.execute(
                "SELECT path, sha256 FROM bronze.source_files WHERE kind = ? ORDER BY path", [kind]).fetchall():
            h.update(f"{path}={digest}\n".encode())
        out.update({f"bronze.{t}": h.hexdigest() for t in tables})
    return out


def build(con, models, now, full=False):
    """Build what changed, in order. Returns one line per model for the run report."""
    prints = bronze_fingerprints(con)
    saved = dict(con.execute("SELECT model, fingerprint FROM meta.model_state").fetchall())
    tables = {r[0] for r in con.execute("SELECT schema_name || '.' || table_name FROM duckdb_tables()").fetchall()}
    report = []
    for m in ordered(models):
        h = hashlib.sha256(m.sql.encode())
        for ref in m.inputs:
            h.update(prints[ref].encode())
        prints[m.name] = mark = h.hexdigest()
        if not full and saved.get(m.name) == mark and m.name in tables:
            rows = con.execute(f"SELECT count(*) FROM {m.name}").fetchone()[0]
            report.append({"model": m.name, "status": "unchanged", "rows": rows, "seconds": 0.0})
            continue
        t = time.perf_counter()
        con.execute("BEGIN")
        try:
            con.execute(f"CREATE OR REPLACE TABLE {m.name} AS\n{m.sql}")
            rows = con.execute(f"SELECT count(*) FROM {m.name}").fetchone()[0]
            took = round(time.perf_counter() - t, 3)
            con.execute("INSERT OR REPLACE INTO meta.model_state VALUES (?, ?, ?, ?, ?)", [m.name, mark, rows, now, took])
            con.execute("COMMIT")
        except Exception as e:
            con.execute("ROLLBACK")
            raise RuntimeError(f"{m.name} failed: {e}") from e
        report.append({"model": m.name, "status": "built", "rows": rows, "seconds": took})
    return report
