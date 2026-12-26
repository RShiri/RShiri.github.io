import json

import pytest

from warehouse import reader

PACKED = {
    "id": "7", "shots": {"_k": ["player", "xg", "goal", "min"], "_v": [[1, 0.25, 1, 1], [0, 0.1, 0, 0], [None, 0.3, 0, 9], [1, 0.2, None, 3]]},
    "nested": {"list": [1, {"player": "kept"}]}, "_n": ["Ana", "Ben"], "_b": ["goal"], "_nk": ["player"]}


def test_unpack_restores_names_and_booleans_and_leaves_numbers():
    d = reader.unpack(PACKED)
    assert d["shots"][0] == {"player": "Ben", "xg": 0.25, "goal": True, "min": 1}
    assert d["shots"][1]["goal"] is False and d["shots"][1]["min"] == 0      # a minute of 0 is not False
    assert d["shots"][2]["player"] is None and d["shots"][3]["goal"] is None
    assert d["nested"] == {"list": [1, {"player": "kept"}]}
    assert not {"_n", "_b", "_nk"} & set(d)


def test_an_unpacked_file_is_left_alone():
    d = {"shots": [{"player": "Ana", "goal": True}]}
    assert reader.unpack(d) is d


def test_parse_season_reads_every_part_and_ignores_the_initialisers():
    text = ('window.LL_DATA=window.LL_DATA||{seasons:{}};window.LL_PLAYERS=window.LL_PLAYERS||{};\n'
            'window.LL_DATA.seasons["2026-27"]={"matches":[{"id":"1","note":"a; b = {c}"}]};\n'
            'window.LL_PLAYERS["2026-27"]=[{"pid":1}];\nwindow.LL_SHOTS["2026-27"]=[];')
    s = reader.parse_season(text)
    assert s["season"] == "2026-27" and s["data"]["matches"][0]["note"] == "a; b = {c}" and s["players"] == [{"pid": 1}] and s["shots"] == []


def test_a_file_with_no_season_is_an_error():
    with pytest.raises(ValueError):
        reader.parse_season("window.X = {};")


def test_discover_takes_season_files_only(source):
    source.write("alpha/data/index.js", "x")
    source.write("alpha/data/stars_2026-27.js", "x")
    paths = [f.path for f in reader.discover(source.root)]
    assert "alpha/data/2026-27.js" in paths and "alpha/matches_detail/a1.js" in paths
    assert not any("index" in p or "stars" in p for p in paths)
    assert {f.competition for f in reader.discover(source.root, ["ucl"])} == {"ucl"}


def test_a_wrong_folder_says_so(tmp_path):
    with pytest.raises(FileNotFoundError, match="leagues"):
        reader.discover(str(tmp_path))


def test_unpack_is_json_safe():
    assert json.loads(json.dumps(reader.unpack(PACKED)))
