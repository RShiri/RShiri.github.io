-- title: Who finishes better than the chances say?
-- answer: {r[0][player]} leads with {r[0][goals]} goals from {r[0][xg]} expected. The z column keeps it honest: of {r[0][tested]} players with 150 shots or more, {r[0][unusual]} are more than two standard deviations from what their chances promised, and luck alone would put about {r[0][by_luck]} there.
-- note: No penalties. Seasons since 2022-23, only in the competitions collected here, so part of a career.
-- chart: player / above_xg
SELECT
  player_name                     AS player,
  shots,
  goals,
  round(xg, 1)                    AS xg,
  round(goals_above_xg, 1)        AS above_xg,
  round(z, 1)                     AS z,
  count(*) OVER ()                AS tested,
  count(*) FILTER (WHERE abs(z) > 2) OVER () AS unusual,
  round(0.0455 * count(*) OVER ())::INTEGER  AS by_luck
FROM gold.player_finishing
WHERE shots >= 150 AND comparable
ORDER BY goals_above_xg DESC
LIMIT 12
