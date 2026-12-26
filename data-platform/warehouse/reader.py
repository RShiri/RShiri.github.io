"""Read RSoccer's data files into plain Python records. Nothing here changes a value.

Three kinds of file:

  leagues/<key>/league.json        one competition: names, ids, source, points deductions
  <key>/data/<season>.js           one season: fixtures, table, player totals, shots (several assignments)
  <key>/matches_detail/<id>.js     one match: shots, goals, passes, line-ups (packed, see unpack)
"""
import hashlib
import json
import os
import re
from dataclasses import dataclass

SEASON_FILE = re.compile(r"^\d{4}-\d{2}\.js$")
ASSIGN = re.compile(r'window\.(LL_DATA\.seasons|LL_PLAYERS|LL_SHOTS)\["([^"]+)"\]\s*=\s*(?=[\[{])')
_decoder = json.JSONDecoder()


@dataclass(frozen=True)
class SourceFile:
    path: str          # relative to the source folder, with forward slashes: the key in bronze.source_files
    kind: str          # competition | season | match
    competition: str
    full: str


def discover(root, competitions=None):
    """Every source file under `root`, in a stable order. `competitions` limits it to some keys."""
    out = []
    leagues = os.path.join(root, "leagues")
    if not os.path.isdir(leagues):
        raise FileNotFoundError(f"{root} does not look like RSoccer: it has no leagues/ folder")
    for key in sorted(os.listdir(leagues)):
        meta = os.path.join(leagues, key, "league.json")
        if not os.path.isfile(meta) or (competitions and key not in competitions):
            continue
        out.append(SourceFile(f"leagues/{key}/league.json", "competition", key, meta))
        data = os.path.join(root, key, "data")
        for name in sorted(os.listdir(data)) if os.path.isdir(data) else []:
            if SEASON_FILE.match(name):
                out.append(SourceFile(f"{key}/data/{name}", "season", key, os.path.join(data, name)))
        detail = os.path.join(root, key, "matches_detail")
        for name in sorted(os.listdir(detail)) if os.path.isdir(detail) else []:
            if name.endswith(".js"):
                out.append(SourceFile(f"{key}/matches_detail/{name}", "match", key, os.path.join(detail, name)))
    return out


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def unpack(doc):
    """Undo RSoccer's packing (tools/pack.py there).

    A list of records is stored once by column name: {"_k": [keys], "_v": [[values], ...]}.
    Player names are an index into "_n" for the keys in "_nk"; booleans are 0/1 for the keys in "_b".
    A file that was never packed comes back as it is.
    """
    if not isinstance(doc, dict) or "_n" not in doc:
        return doc
    names, bools, name_keys = doc["_n"], set(doc.get("_b") or ()), set(doc.get("_nk") or ())

    def value(key, v):
        if key in name_keys and isinstance(v, int) and not isinstance(v, bool):
            return names[v]
        if key in bools and v in (0, 1) and not isinstance(v, bool):
            return v == 1
        return walk(v)

    def walk(o):
        if isinstance(o, list):
            return [walk(x) for x in o]
        if not isinstance(o, dict):
            return o
        if "_k" in o and "_v" in o:
            return [{k: value(k, v) for k, v in zip(o["_k"], row)} for row in o["_v"]]
        return {k: walk(v) for k, v in o.items() if k not in ("_n", "_b", "_nk")}

    return walk(doc)


def parse_match(text):
    """`window.MATCH_DETAIL = {...};` to the full record."""
    return unpack(json.loads(text[text.index("=") + 1:].strip().rstrip(";")))


def parse_season(text):
    """A season bundle to {"season", "data", "players", "shots"}; a part the file lacks is empty."""
    out = {"season": None, "data": {}, "players": [], "shots": []}
    part = {"LL_DATA.seasons": "data", "LL_PLAYERS": "players", "LL_SHOTS": "shots"}
    for m in ASSIGN.finditer(text):
        out[part[m.group(1)]], _ = _decoder.raw_decode(text, m.end())
        out["season"] = out["season"] or m.group(2)
    if out["season"] is None:
        raise ValueError("no season found in the file")
    return out
