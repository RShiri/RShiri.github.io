-- title: Who passes the ball into the box this season?
-- answer: {r[0][player]} completes {r[0][per_90]} passes into the penalty area per 90 minutes for {r[0][club]}. Counted from {r[0][passes_read]} passes.
-- note: Season 2026-27 so far, five leagues, at least 900 minutes. A pass counts when it starts outside the area and is completed inside it. Corners are left out, free kicks are in.
-- chart: player / per_90
WITH season AS (
  SELECT p.*, format('{:,}', sum(p.passes) OVER ()::BIGINT) AS passes_read
  FROM gold.player_seasons p
  JOIN silver.competitions c USING (competition)
  WHERE p.season = '2026-27' AND c.comparable AND NOT c.is_cup
)
SELECT
  player_name                                     AS player,
  team_name                                       AS club,
  minutes,
  passes_into_box                                 AS into_box,
  round(90 * passes_into_box / minutes, 2)        AS per_90,
  key_passes,
  passes_read
FROM season
WHERE minutes >= 900
ORDER BY per_90 DESC, minutes DESC
LIMIT 12
