import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline import embedding as E
from pipeline import page_data

DATA = E.DATA
FIXTURE = Path(__file__).parent / "fixtures" / "learned_top8.json"


@pytest.fixture(scope="module")
def train():
    return E.Season(E.TRAIN[0]), E.Season(E.TRAIN[1])


@pytest.fixture(scope="module")
def saved():
    return json.loads((DATA / "embedding_eval.json").read_text(encoding="utf-8"))


def test_nothing_that_names_a_player_or_club_is_a_feature():
    for g in E.GROUPS:
        assert not set(E.feature_names(g)) & E.FORBIDDEN


def test_features_do_not_react_to_club_league_age_or_value(train):
    a, _ = train
    rows = a.rows["W"]
    changed = rows.assign(team="X", team_id=1, league="ISR1", score=0)
    np.testing.assert_array_equal(E.rates(rows, "W"), E.rates(changed, "W"))


def test_rank_counts_ties_against_us_and_uses_his_best_entry():
    sim = np.array([[0.5, 0.5, 0.9, 0.1], [0.2, 0.8, 0.3, 0.7]])
    own = np.array([[True, False, False, False], [True, False, False, True]])
    assert E.rank_of_self(sim, own).tolist() == [3, 2]
    assert E.metrics([1, 8, 9]) == {"hit1": 1 / 3, "hit8": 2 / 3, "mrr": pytest.approx((1 + 1 / 8 + 1 / 9) / 3)}


def test_score_is_the_gaussian_log_likelihood_ratio():
    psi = np.array([3.0, 0.5])
    x, y = np.array([[1.2, -0.4]]), np.array([[0.7, 0.9]])

    def logpdf(v, cov):
        return -0.5 * (v @ np.linalg.inv(cov) @ v + np.log(np.linalg.det(cov)))
    want = 0.0
    for d, s in enumerate(psi):
        v = np.array([x[0, d], y[0, d]])
        same, other = np.array([[s + 1, s], [s, s + 1]]), np.eye(2) * (s + 1)
        # the determinants are the same for every pair, so the module leaves them out
        want += logpdf(v, same) - logpdf(v, other) + 0.5 * np.log(np.linalg.det(same) / np.linalg.det(other))
    got = E.score({"method": "plda", "psi": psi}, x, y)[0, 0]
    assert got == pytest.approx(want)


def test_within_player_noise_is_one_after_the_projection(train):
    a, b = train
    p = E.pairs(a, b)
    m = E.fit(E.moments(a, b, p), ridge=1e-6, pool=0, dims=5)
    q = p[p["group"] == "CB"]
    d = E.embed(m["CB"], a.z["CB"], a.n90["CB"])[q["ia"]] - E.embed(m["CB"], b.z["CB"], b.n90["CB"])[q["ib"]]
    np.testing.assert_allclose((d ** 2).mean(0) / 2, 1, atol=0.01)


def test_folds_split_players_and_pairs_are_the_same_person(train):
    a, b = train
    p = E.pairs(a, b)
    assert p["base"].is_unique and np.bincount(E.folds(p)).min() >= len(p) // E.FOLDS
    for r in p.sample(50, random_state=1).itertuples():
        assert a.rows[r.group]["base"][r.ia] == b.rows[r.group]["base"][r.ib] == r.base


def test_a_random_projection_does_not_beat_the_learned_one(train):
    """The harness itself has no leak: junk scores like chance, and shuffled pairs learn little."""
    a, b = train
    p = E.pairs(a, b)
    f = E.folds(p)
    rng = np.random.default_rng(0)
    junk = {g: {"k": np.ones(len(E.feature_names(g))), "V": np.zeros((len(E.feature_names(g)), 3)), "psi": np.ones(3), "method": "plda"} for g in E.GROUPS}
    assert E.metrics(E.ranks_embedding(junk, a, b, p))["hit8"] < 0.05
    real = E.metrics(E.ranks_embedding(E.fit(E.moments(a, b, p[f != 0])), a, b, p[f == 0]))["mrr"]
    shuffled = p.copy()
    for g, i in p.groupby("group").groups.items():
        shuffled.loc[i, "ib"] = rng.permutation(p.loc[i, "ib"].to_numpy())
    fake = E.metrics(E.ranks_embedding(E.fit(E.moments(a, b, shuffled[f != 0])), a, b, p[f == 0]))["mrr"]
    assert real > fake


def test_saved_result_is_reproduced_by_the_code(saved):
    """The numbers on the page come from this code and these files."""
    a, b = E.Season(E.TEST[0]), E.Season(E.TEST[1])
    p = E.pairs(a, b)
    t = saved["test"]
    assert len(p) == t["same_position"] == t["all"]["n"]
    for name, r in (("learned", E.ranks_embedding(E.trained(saved["chosen"]), a, b, p)), ("current", E.ranks_current(a, b, p))):
        for cut, mask in (("all", slice(None)), ("changed_club", p["club_changed"])):
            got = {k: round(v, 3) for k, v in E.metrics(r[mask]).items()}
            assert got == t[cut]["methods"][name]
    assert t["all"]["ci95"]["learned_minus_current"]["hit8"][0] > 0


def test_the_choice_was_made_without_the_test_season(saved):
    v = saved["validation"]
    assert (v["query"], v["target"]) == E.TRAIN and saved["test"]["target"] not in E.TRAIN
    assert saved["chosen"] in E.GRID


def test_page_vectors_give_the_same_look_alikes():
    """Rounding to tenths for the page must barely change who comes up."""
    season = "2025-26"
    model = E.load_model()
    s = E.Season(season)
    want, same, total = {}, 0, 0
    for g in E.GROUPS:
        f = json.loads((DATA / "page" / season / f"{g}.json").read_text(encoding="utf-8"))
        m = json.loads((DATA / "embedding.json").read_text(encoding="utf-8"))["groups"][g]
        v = np.array(f["vec"]) / E.SCALE
        c, q = np.array(m["c"]), np.array(m["q"])
        exact = E.embed(model[g], s.z[g], s.n90[g])
        def sims(x):
            r = (x * c) @ x.T - (x ** 2 @ q)[:, None] - (x ** 2 @ q)[None]
            np.fill_diagonal(r, -np.inf)
            return np.argsort(-r, 1)[:, :8]
        a, b = sims(v), sims(exact)
        same += sum(len(set(i) & set(j)) for i, j in zip(a, b))
        total += a.size
        ids = s.rows[g]["id"]
        assert page_data.short_id(ids[0]) == f["first"] and len(ids) == f["n"]
        for i in range(5, len(ids), len(ids) // 3):
            want[ids[i]] = {"name": s.rows[g]["name"][i], "top": [ids[j] for j in b[i]]}
    assert same / total > 0.95
    if os.environ.get("UPDATE_FIXTURES"):
        FIXTURE.write_text(json.dumps({"season": season, "players": want}, ensure_ascii=False, indent=1), encoding="utf-8")
    assert json.loads(FIXTURE.read_text(encoding="utf-8"))["players"] == want, "run with UPDATE_FIXTURES=1 after refitting"


def test_page_files_carry_the_universe_unchanged():
    u = json.loads((DATA / "universe_2024-25.json").read_text(encoding="utf-8"))
    ix = json.loads((DATA / "page" / "2024-25" / "index.json").read_text(encoding="utf-8"))
    by_id = {str(p["id"].removeprefix("fotmob:")): p for p in u["players"]}
    assert len(ix["id"]) == len(by_id)
    for i in range(0, len(ix["id"]), 211):
        p = by_id[str(ix["id"][i])]
        assert (ix["name"][i], ix["minutes"][i], ix["value"][i], ix["age"][i]) == (p["name"], p["minutes"], p.get("value_eur"), p.get("age"))
        assert ix["teams"][ix["team"][i]] == [p["team"], p["team_id"]] and ix["groups"][ix["group"][i]] == p["group"]
    g = json.loads((DATA / "page" / "2024-25" / "GK.json").read_text(encoding="utf-8"))
    gk = [p for p in u["players"] if p["group"] == "GK"]
    assert g["pct"]["save_pct"] == [p["pct"]["save_pct"] for p in gk] and g["team_share"] == [p["team_share"] for p in gk]


def test_whole_numbers_and_two_decimals():
    from pipeline.build import _plain
    assert (_plain(0.04), _plain(7.234), _plain(25.0), _plain("x"), _plain(np.float64(3))) == (0.04, 7.23, 25, "x", 3)
