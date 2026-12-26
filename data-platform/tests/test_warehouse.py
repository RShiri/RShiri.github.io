import json
import os

import duckdb
import pytest

from warehouse import checks, cli, models, questions


@pytest.fixture
def go(source, tmp_path):
    """Run the warehouse on the small source; go.q asks the database something."""
    db = str(tmp_path / "w.duckdb")

    class Go:
        db_path, src = db, source

        def __call__(self, **kw):
            return cli.run(source.root, db, log=lambda *_: None, version="test", **kw)

        def q(self, sql):
            with duckdb.connect(db, read_only=True) as con:
                return con.execute(sql).fetchall()
    return Go()


def dump(go):
    """Every row of every silver and gold table, in an order that does not depend on how it was built."""
    with duckdb.connect(go.db_path, read_only=True) as con:
        tables = [t for t, in con.execute("SELECT schema_name || '.' || table_name FROM duckdb_tables() "
                                          "WHERE schema_name IN ('silver', 'gold') ORDER BY 1").fetchall()]
        return {t: sorted(map(repr, con.execute(f"SELECT * FROM {t}").fetchall())) for t in tables}


# ---------------------------------------------------------------- incremental and idempotent

def test_second_run_does_nothing(go):
    first, _ = go()
    before = dump(go)
    second, _ = go()
    assert first["files"]["new"] == first["files"]["files"] and first["models_unchanged"] == 0
    assert second["files"]["unchanged"] == second["files"]["files"] and second["models_built"] == 0
    assert dump(go) == before


def test_one_changed_file_loads_alone_and_ends_like_a_full_build(go):
    go()
    path = os.path.join(go.src.root, "alpha", "matches_detail", "a2.js")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.replace('"xg": 0.4', '"xg": 0.45'))
    s, _ = go()
    assert (s["files"]["changed"], s["files"]["new"], s["files"]["removed"]) == (1, 0, 0)
    assert s["models_built"] > 0 and s["models_unchanged"] > 0             # the club tables read no match file
    assert go.q("SELECT count(*) FROM silver.shots WHERE match_id = 'a2'") == [(2,)]
    step_by_step = dump(go)
    go(full=True)
    assert dump(go) == step_by_step


def test_a_file_that_is_gone_takes_its_rows_with_it(go):
    go()
    os.remove(os.path.join(go.src.root, "alpha", "matches_detail", "a2.js"))
    s, _ = go()
    assert s["files"]["removed"] == 1
    assert go.q("SELECT count(*) FROM bronze.match_shots WHERE match_id = 'a2'") == [(0,)]
    assert go.q("SELECT has_events FROM silver.matches WHERE match_id = 'a2'") == [(False,)]


def test_a_broken_file_leaves_the_last_good_rows(go):
    go()
    go.src.write("alpha/matches_detail/a1.js", "window.MATCH_DETAIL = {broken")
    with pytest.raises(ValueError):
        go()
    assert go.q("SELECT count(*) FROM bronze.match_shots WHERE match_id = 'a1'") == [(5,)]


# ---------------------------------------------------------------- what the models say

def test_clubs_with_several_spellings_are_one(go):
    go()
    names = dict(go.q("SELECT source_name, team_id FROM silver.team_names"))
    assert names["Malaga"] == names["Málaga"] == "fm:3"
    assert names["AC Milan"] == names["Milan"] == "fm:9"
    assert go.q("SELECT team_name FROM silver.teams WHERE team_id IN ('fm:3', 'fm:9') ORDER BY 1") == [("Milan",), ("Málaga",)]


def test_table_from_results_with_a_deduction(go):
    go()
    rows = go.q("SELECT team_name, points, deducted, goals_for, goals_against, place FROM gold.team_seasons "
                "WHERE competition = 'alpha' ORDER BY team_name")
    assert rows == [("Blues", 1, 0, 1, 2, 3), ("Málaga", 1, 0, 0, 0, 2), ("Reds", 1, 2, 2, 1, 1)]


def test_own_goal_belongs_to_the_other_line_up(go):
    go()
    assert go.q("SELECT g.side, a.source_name, a.side FROM silver.goals g JOIN silver.appearances a "
                "ON a.match_id = g.match_id AND a.player_id = g.scorer_id WHERE g.own_goal") == [("home", "Ana Blues", "away")]


def test_unknown_is_not_zero(go):
    go()
    assert go.q("SELECT DISTINCT shots, xg_for FROM gold.team_matches WHERE match_id = 'u2'") == [(None, None)]


def test_game_states_split_minutes_and_shots(go):
    go()
    rows = {(r[0], r[1]): r[2:] for r in go.q(
        "SELECT t.team_name, state, minutes, shots, goals FROM gold.game_states g JOIN silver.teams t USING (team_id) WHERE match_id = 'a1'")}
    # 1-0 at 10', 1-1 at 60', 2-1 at 80' (own goal). A shot in the minute of a goal counts before it.
    assert rows[("Reds", "level")] == (30, 2, 1)
    assert rows[("Reds", "ahead")] == (60, 1, 0)
    assert rows[("Blues", "behind")] == (60, 1, 1)
    assert sum(r[0] for (team, _), r in rows.items() if team == "Reds") == 90
    assert go.q("SELECT count(*) FROM gold.game_states WHERE match_id = 'u1'") == [(0,)]       # extra time is left out


def test_passes_into_the_box(go):
    go()
    # of four: one completed from outside, one corner, one that began inside, one that failed
    assert go.q("SELECT count(*), count(*) FILTER (WHERE into_box) FROM silver.passes") == [(4, 1)]


def test_every_model_keeps_its_grain(go):
    go()
    keys = {"silver.matches": "match_id", "silver.teams": "team_id", "silver.players": "player_id", "silver.shots": "shot_id",
            "silver.goals": "goal_id", "silver.team_names": "source_name", "silver.competitions": "competition",
            "silver.passes": "match_id, pass_no", "gold.team_matches": "match_id, team_id",
            "gold.team_seasons": "competition, season, team_id", "gold.player_finishing": "player_id",
            "gold.player_seasons": "competition, season, team_id, player_id", "gold.game_states": "match_id, team_id, state",
            "gold.collection_summary": "competition"}
    for table, key in keys.items():
        assert go.q(f"SELECT {key} FROM {table} GROUP BY ALL HAVING count(*) > 1") == [], table


# ---------------------------------------------------------------- the checks catch what they are for

def test_checks_on_good_data(go):
    s, results = go()
    by = {r["check"]: r for r in results}
    assert s["checks"]["fail"] == 0, [r["check"] for r in results if r["status"] == "fail"]
    assert by["score_equals_goals"]["status"] == "known finding" and by["score_equals_goals"]["sample"][0][0] == "u1"
    assert by["played_matches_have_events"]["rows"] == 1


@pytest.mark.parametrize("old, new, check", [
    ('0.05', '1.05', "xg_is_a_probability"),
    ('"x": 90.0', '"x": 190.0', "on_the_pitch"),
    ('"mins": 90', '"mins": 95', "minutes_make_sense"),
    ('"player": "Kai Blues"', '"player": "Nobody"', "events_find_their_player"),
])
def test_a_bad_file_fails_the_run(go, old, new, check):
    path = os.path.join(go.src.root, "alpha", "matches_detail", "a2.js")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    assert old in text
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.replace(old, new))
    _, results = go()
    assert {r["check"]: r["status"] for r in results}[check] == "fail"


def test_more_than_the_known_number_fails():
    assert checks.status("warn", 0, 5) == "pass"
    assert checks.status("warn", 5, 5) == "known finding"
    assert checks.status("warn", 6, 5) == "fail"
    assert checks.status("error", 1, 0) == "fail"


def test_exit_codes(source, tmp_path):
    db = ["--db", str(tmp_path / "x.duckdb"), "--no-out"]
    assert cli.main(["--source", source.root, *db]) == 0
    assert cli.main(["--source", str(tmp_path / "nowhere"), *db]) == 2


# ---------------------------------------------------------------- the SQL folder

def test_every_file_is_described():
    for m in models.read_models().values():
        assert m.description and m.grain, m.name
    assert all(c["title"] and c["kind"] for c in checks.read_checks())
    assert all(c["finding"] for c in checks.read_checks() if c["severity"] == "warn")
    assert 6 <= len(questions.read_questions()) <= 8


def test_models_run_after_what_they_read():
    order = [m.name for m in models.ordered(models.read_models())]
    assert order.index("silver.team_names") < order.index("silver.matches") < order.index("silver.shots") < order.index("gold.team_matches")


@pytest.mark.parametrize("sqls, message", [
    ({"silver.a": "SELECT * FROM silver.b", "silver.b": "SELECT * FROM silver.a"}, "circle"),
    ({"silver.a": "SELECT * FROM silver.missing"}, "no file builds"),
    ({"silver.a": "SELECT * FROM gold.b", "gold.b": "SELECT 1"}, "may only read"),
])
def test_bad_graphs_are_refused(sqls, message):
    with pytest.raises(ValueError, match=message):
        models.ordered({n: models.Model(n, s, inputs=models.references(s)) for n, s in sqls.items()})


def test_a_table_named_in_a_comment_is_not_an_input():
    assert models.references("SELECT 1 -- see silver.teams\nFROM bronze.match_shots") == ("bronze.match_shots",)


# ---------------------------------------------------------------- what the page reads

def test_committed_output_is_complete():
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
    data = {}
    for name in ("run", "checks", "counts", "questions", "history"):
        with open(os.path.join(out, name + ".json"), encoding="utf-8") as fh:
            data[name] = json.load(fh)
    assert {c["check"] for c in data["checks"]} == {c["check"] for c in checks.read_checks()}
    assert [q["sql"] for q in data["questions"]] == [q["sql"] for q in questions.read_questions()]
    assert not any("{r[" in q["answer"] for q in data["questions"])
    assert data["counts"]["total"]["shots"] == sum(c["shots"] for c in data["counts"]["competitions"])
