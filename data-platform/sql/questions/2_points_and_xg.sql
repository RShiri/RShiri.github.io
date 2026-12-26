-- title: Which teams won more points than their chances deserved?
-- answer: xG difference explains {r[0][explained]}% of the points in {r[0][seasons]} finished league seasons by a club. {r[0][club]} {r[0][season]} beat the line by the most: {r[0][points]} points, {r[0][above_line]} more than the line gives.
-- note: Premier League and La Liga, finished seasons only. The line is a least-squares fit, done in SQL.
-- chart: club_season / above_line
WITH finished AS (
  SELECT t.*, t.points + t.deducted AS won
  FROM gold.team_seasons t
  JOIN silver.competitions c USING (competition)
  WHERE t.played = 38 AND t.matches_with_events = 38 AND c.comparable AND NOT c.is_cup
), line AS (
  SELECT regr_slope(won, xg_difference) AS slope, regr_intercept(won, xg_difference) AS start,
         regr_r2(won, xg_difference) AS r2, count(*) AS seasons
  FROM finished
)
SELECT
  team_name || ' ' || season                                   AS club_season,
  team_name                                                    AS club,
  season,
  won                                                          AS points,
  round(xg_difference, 1)                                      AS xg_difference,
  round(won - (start + slope * xg_difference), 1)              AS above_line,
  round(100 * r2)::INTEGER                                     AS explained,
  seasons
FROM finished, line
ORDER BY above_line DESC
LIMIT 10
