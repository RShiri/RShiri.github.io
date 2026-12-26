"""The claims: nothing leaks, and the page says what the files say."""
import json
import re

import numpy as np
import pandas as pd
import pytest

import run
from travel import evaluate as E
from travel import model as M
from travel import suppliers
from travel.settings import CUT, METRICS, ROOT, TEST_START, TRAIN_UNTIL

SPEC = run.load("choice.json")["spec"]


def test_what_happened_in_2026_cannot_reach_a_forecast(real):
    _, _, pairs = real
    fc, train = run.fitted(pairs, SPEC)
    assert train.to_start.max() <= TRAIN_UNTIL < TEST_START
    spoiled = pairs.copy()
    late = spoiled.to_start > TRAIN_UNTIL
    after = [c for m in METRICS for c in (f"{m}_b", f"{m}_true")]
    spoiled[after] = spoiled[after].astype(float)
    spoiled.loc[late, after] = 1e6
    other, _ = run.fitted(spoiled, SPEC)
    todo, bad = pairs[pairs.to_start == TEST_START], spoiled[spoiled.to_start == TEST_START]
    for m in METRICS:
        assert np.array_equal(fc.ratio(todo, m), other.ratio(bad, m))


def test_the_frozen_file_is_what_the_code_gives(real):
    _, _, pairs = real
    fc, _ = run.fitted(pairs, SPEC)
    todo = pairs[pairs.to_start == TEST_START].reset_index(drop=True)
    f = pd.read_csv(run.FROZEN)
    for m in METRICS:
        assert np.allclose(fc.ratio(todo, m) * todo[f"{m}_base_b"], f[f"{m}_forecast"], atol=6e-4)


def test_forecasts_are_made_once(real):
    with pytest.raises(SystemExit):
        run.freeze(real[2])


def test_no_signing_of_a_club_sits_on_both_sides(real):
    train = run.training(real[2])
    fold = E.fold_of(train)
    assert (pd.Series(fold).groupby(train.team_id_b).nunique() == 1).all() and len(set(fold)) == 5


def test_a_model_of_shuffled_outcomes_is_worse_than_the_average(real):
    train = run.training(real[2])
    rng = np.random.default_rng(3)
    for m in METRICS:
        train[f"{m}_true"] = train[f"{m}_true"].to_numpy()[rng.permutation(len(train))]
    out, test = E.cross_validate(train, **SPEC)
    assert E.gain(E.table(out, test.n90_b), "average") < 0.01


def test_a_wider_range_for_fewer_matches():
    fc = run.frozen_model()
    for m in METRICS:
        (a, b), (c, d) = fc.spread(m, np.array([1.0]), np.array([1.0]), [5]), fc.spread(m, np.array([1.0]), np.array([1.0]), [30])
        assert b - a > d - c > 0


def test_scoring_starts_after_the_data_of_the_forecasts():
    s = run.load("suppliers.json")
    assert s["cut"] == CUT and s["last_match"] > CUT


def test_a_number_counted_another_way_stops_the_run():
    n = 50
    x = np.arange(1, n + 1)
    both = pd.DataFrame({f"{m}_{s}": x for m in suppliers.NAMES.values() for s in "wf"})
    assert suppliers.agreement(both).passes.all()
    both["tackles_w"] = x * 1.45
    a = suppliers.agreement(both).set_index("metric")
    assert not a.passes["tackles"] and a.passes["shots"]


def test_published_scores_can_be_computed_again():
    said = run.load("score.json")
    _, _, j = run.scored()
    big = j[j.n90 >= 3].reset_index(drop=True)
    out, mv = run.as_out(big), big.moved.to_numpy(bool)
    t = E.table(out, big.n90, mv)
    for b in ("same", "pulled", "average"):
        assert round(E.gain(t, b), 4) == said["movers"][f"gain_over_{b}"][0]


def test_every_number_on_the_page_is_in_the_results():
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", (ROOT / "index.html").read_text(encoding="utf-8")))
    s, k, c, u = (run.load(f) for f in ("score.json", "retention.json", "choice.json", "suppliers.json"))
    p = lambda x: f"{round(100 * x)}%"
    same, pulled, passing = s["movers"]["gain_over_same"], s["movers"]["gain_over_pulled"], s["by_metric_over_pulled"]["passes"]
    tackles = next(m for m in u["metrics"] if m["metric"] == "tackles")
    shots = next(m for m in u["metrics"] if m["metric"] == "shots")
    r = s["ranges"]
    for line in (
        f"{p(same[0])} less error than \"he repeats last season\". 90% interval: {p(same[1])} to {p(same[2])}.",
        f"{p(pulled[0])} less error, interval {p(pulled[1])} to {p(pulled[2])}", f"{p(passing[0])} less error on passing", f"Interval {p(passing[1])} to {p(passing[2])}",
        f"{r['held']:,} of {r['made']:,} ranges held", f"held {p(r['held'] / r['made'])}", f"checked it on {s['scored']} transfers",
        f"{s['moves_into_five_leagues']} players moved into these leagues. {s['too_few_minutes']} of them",
        f"{u['players_compared']:,} players", f"Shots agree for {100 * shots['identical']:.1f}%", f"one source counts {p(tackles['ratio'] - 1)} more",
        f"{c['learned_from']['new_league']} season pairs across two leagues", f"{c['learned_from']['moved']} moves up to 2025-26",
    ):
        assert line in text, line
    assert pulled[1] < 0 < pulled[2]                           # "no clear gain"
    for season in ("learned", "repeat"):                       # "about 60%", "about 90%" and "75 to 80%" in the first lines
        assert abs(k["passes"]["moved"][season]["kept"] - 0.60) < 0.06 and abs(k["passes"]["stayed"][season]["kept"] - 0.90) < 0.05
        assert 0.74 <= k["aerials_won"]["moved"][season]["kept"] <= 0.81
    assert len(json.loads((ROOT / "out" / "page" / "moves.json").read_text(encoding="utf-8"))) == s["scored"]
