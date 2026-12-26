-- title: Which season totals are filed under the wrong club?
-- answer: {r[0][rows_found]} of them. {r[0][player]} is the clearest: {r[0][goals]} goals in {r[0][season]}, listed under {r[0][listed_under]}, after {r[0][minutes_there]} minutes there, and not under {r[0][played_for]}.
-- note: A question about the data and not about football. The published totals keep one row per player and season; the warehouse counts from line-ups and splits by club.
-- chart: player / minutes_at_main
SELECT
  player_name            AS player,
  season,
  listed_club            AS listed_under,
  minutes_there,
  main_club              AS played_for,
  minutes_at_main,
  published_goals        AS goals,
  count(*) OVER ()       AS rows_found
FROM gold.season_totals_at_wrong_club
ORDER BY published_goals DESC, minutes_at_main DESC
LIMIT 10
