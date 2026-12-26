"""The headline numbers have one home, assets/data/site_facts.json. These tests fail when
  * a number written on the home page or in a CV source disagrees with it, or
  * the data in this repo no longer gives the number.

    python -m pytest tests
"""
import html
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
F = json.loads((ROOT / "assets/data/site_facts.json").read_text(encoding="utf-8"))["facts"]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def text(path):
    t = (ROOT / path).read_text(encoding="utf-8")
    t = re.sub(r"<(script|style|svg)\b.*?</\1>", " ", t, flags=re.S)
    t = re.sub(r"</?(span|b|em|small|i|strong|a)\b[^>]*>", "", t)       # inline tags do not split a sentence
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))


def shown(value, fmt=None):
    if fmt == "pct":
        return f"{round(value * 100)}%"
    return f"{value:,}" if isinstance(value, (int, float)) else value


# How each number is written in a sentence. "~" before a number means rounded to the nearest hundred (or thousand).
N = r"(~?\d[\d,.]*\+?[MK%]?)"
SENTENCES = [
    (N + r" [Pp]layers(?: scouted|, find|\.| in (?:12|twelve) leagues)", "players_scouted"),
    (r"players in " + N + r" leagues", "leagues"),
    (N + r" players who changed leagues", "league_movers"),
    (N + r" real (?:transfers|moves)", "transfers_backtested"),
    (N + r" moves into", "squad_fit_moves"),
    (N + r" of the top half by fit", ("squad_fit_top_half", "pct")),
    (N + r" of the bottom half", ("squad_fit_bottom_half", "pct")),
    (N + r" matches(?: since 2022-23| and 100,000| analysed|, 100,000|, two sources)", "matches_analysed"),
    (N + r" (?:shots (?:valued by|from WhoScored|from 2022-23)|shots\), survives)", "shots_valued"),
    (N + r" (?:real|training) shots", "xg_training_shots"),
    (N + r" ?Shots modelled", "xg_training_shots"),
    (N + r" (?:unseen shots|shots (?:of|from) (?:the new|a season|the 2026-27))", "holdout_shots"),
    (r"(?:predicted|: )\s?" + N + r" goals", "holdout_xg"),
    (N + r" (?:were )?scored", "holdout_goals"),
    (r"all but " + N + r" of them new", "holdout_shots_in_training"),
    (N + r" take-ons", "takeons"),
    (N + r" matches and 82,310", "winprob_matches"),
    (r"tested blind on " + N, "winprob_tested_blind"),
    (N + r" tests\b", "amb_tests"),
    (r"(?:signs|reads) " + N, "amb_readable"),
    (r"(?:against|vs) " + N + r" (?:for a )?baseline", "amb_baseline"),
    (N + r" clubs in five", "economy_clubs"),
    (N + r" deals", "economy_deals"),
    (r"fee found for " + N, "economy_fees_found"),
    (N + r" ?transfer fees found", "economy_fees_found"),
]
PAGES = ["index.html"] + sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "cv-src").glob("*.html"))


def agrees(written, key):
    key, fmt = key if isinstance(key, tuple) else (key, None)
    value = F[key]
    if written.startswith("~"):
        n = int(written[1:].replace(",", "").rstrip("."))
        return n == round(value, -3 if n % 1000 == 0 else -2)
    says = shown(value, fmt)
    return written.rstrip(".,") in (says, says.rstrip("+"))      # "4,000+ matches" or "more than 4,000 matches"


@pytest.mark.parametrize("page", PAGES)
def test_numbers_in_sentences(page):
    t, wrong, found = text(page), [], 0
    for pattern, key in SENTENCES:
        for m in re.finditer(pattern, t):
            found += 1
            if not agrees(m[1], key):
                wrong.append(f'"{m[0]}" but {key} = {F[key[0] if isinstance(key, tuple) else key]}')
    assert not wrong, "\n".join(wrong)
    assert found >= 4, f"only {found} numbers recognised in {page}: the wording changed, update SENTENCES"


def test_every_pattern_still_matches_something():
    everything = " ".join(text(p) for p in PAGES)
    assert not [p for p, k in SENTENCES if not re.search(p, everything)]


def test_data_fact_attributes():
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    tags = re.findall(r'data-fact="(\w+)"(?: data-fmt="(\w+)")?[^>]*>([^<]*)<', page)
    assert len(tags) > 15
    for key, fmt, written in tags:
        assert key in F, f"{key} is not in site_facts.json"
        if F[key] is not None and written.strip():
            assert written == shown(F[key], fmt), f"{key}: the page says {written}"
    for keys in re.findall(r'data-(?:when|unless)="([\w,]+)"', page):
        assert all(k in F for k in keys.split(","))


def test_hero_percentiles_are_his_row():
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    d = load("assets/data/sf_compare.json")
    p = next(x for x in d["players"] if x["n"] == "Lamine Yamal")
    bars = [(html.unescape(a), int(b)) for a, b in re.findall(r'<div class="smp-bar[^>]*><span title="([^"]+)">.*?<b>(\d+)</b>', page)]
    assert bars == [(m[1], v) for m, v in zip(d["groups"][p["g"]], p["p"]) if v is not None]
    assert f'#{p["r"]} of {d["of"][p["g"]]}' in page


# ---- the numbers against the data in this repo ----
def test_scout_finder_numbers():
    u = load("scout-finder/data/universe_2025-26.json")
    assert F["players_scouted"] == len(u["players"])
    assert F["leagues"] == len(u["meta"]["leagues"])
    assert F["league_movers"] == load("scout-finder/data/beta_fit.json")["n"]
    assert F["transfers_backtested"] == load("scout-finder/data/backtest_train.json")["transfers"]
    fit = load("scout-finder/data/squad_fit_backtest.json")
    assert F["squad_fit_moves"] == fit["moves"]
    assert F["squad_fit_top_half"] == round(fit["halves"]["top"]["success"], 2)
    assert F["squad_fit_bottom_half"] == round(fit["halves"]["bottom"]["success"], 2)
    test = load("scout-finder/data/embedding_eval.json")["test"]["all"]["methods"]
    assert round(F["similarity_hit_learned"], 3) == round(test["learned"]["hit8"], 3)
    assert round(F["similarity_hit_baseline"], 3) == round(test["current"]["hit8"], 3)


def test_warehouse_numbers_match_its_last_run():
    assert F["warehouse_tests"] == len(load("data-platform/out/checks.json"))
    assert str(F["warehouse_matches"]) in json.dumps(load("data-platform/out/counts.json"))


def test_rounded_claims_stay_below_the_counts():
    for claim, count in (("matches_analysed", "matches_counted"), ("shots_valued", "shots_counted")):
        assert int(F[claim].rstrip("+").replace(",", "")) <= F[count]


def test_shares_are_shares():
    for key in ("similarity_hit_learned", "similarity_hit_baseline"):
        assert F[key] is None or 0 < F[key] <= 1, f"{key} is a share: write 0.41, not 41"


def test_xg_holdout_table():
    page = (ROOT / "xg-model/index.html").read_text(encoding="utf-8")
    table = re.search(r'id="holdout-table".*?</table>', page, re.S)[0]
    rows = [[float(c.replace(",", "")) for c in re.findall(r"<td>([\d,.]+)</td>", r)] for r in re.findall(r"<tr.*?</tr>", table, re.S)]
    *leagues, total = [r for r in rows if r]
    assert [round(sum(c), 1) for c in zip(*leagues)] == total
    assert [F["holdout_shots"], F["holdout_xg"], F["holdout_goals"]] == [total[0], round(total[1]), total[2]]


def test_takeons():
    d = load("assets/data/yamal_takeons.json")
    assert (F["takeons_won"], F["takeons_failed"]) == (len(d["won"]), len(d["failed"]))
    assert F["takeons"] == F["takeons_won"] + F["takeons_failed"]


def test_win_probability():
    d = load("assets/data/winprob/model_params.json")
    parts = [re.search(r"(\d+) matches, (\d+) shots", s) for s in d["generated_from"]]
    assert F["winprob_matches"] == sum(int(m[1]) for m in parts)
    assert F["winprob_shots"] == sum(int(m[2]) for m in parts)
    assert F["winprob_tested_blind"] == d["brier"]["n_eval"]
