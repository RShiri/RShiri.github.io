-- title: Does pressing win points?
-- answer: Teams that press the most (fifth 1) take {r[0][points_per_match]} points a match, those that press the least {r[4][points_per_match]}. Compared with itself, though, a team takes only {r[0][own_gain]} points a match more in the half of its games where it presses harder. Much of the gap is that good teams press, not that pressing makes a team good.
-- note: PPDA is the passes a side allows for each defensive action, so low means a hard press. Sides that trail press more, which hides part of the effect inside one team.
-- chart: pressing / points_per_match
WITH rows_ AS (
  SELECT m.*, avg(ppda) OVER season AS season_ppda, median(ppda) OVER season AS usual_ppda
  FROM gold.team_matches m
  JOIN silver.competitions c USING (competition)
  WHERE m.has_events AND m.counts_for_table AND c.comparable
  WINDOW season AS (PARTITION BY m.competition, m.season, m.team_id)
), teams AS (
  SELECT competition, season, team_id, season_ppda, avg(points) AS ppm, avg(np_xg_for - np_xg_against) AS xgd,
         avg(points) FILTER (WHERE ppda < usual_ppda) - avg(points) FILTER (WHERE ppda > usual_ppda) AS own_gain
  FROM rows_ GROUP BY ALL
), ranked AS (
  SELECT *, ntile(5) OVER (ORDER BY season_ppda) AS fifth, avg(own_gain) OVER () AS gain FROM teams
)
SELECT
  'Fifth ' || fifth                       AS pressing,
  count(*)                                AS team_seasons,
  round(avg(season_ppda), 1)              AS ppda,
  round(avg(ppm), 2)                      AS points_per_match,
  round(avg(xgd), 2)                      AS xg_diff_per_match,
  round(any_value(gain), 2)               AS own_gain
FROM ranked
GROUP BY fifth
ORDER BY fifth
