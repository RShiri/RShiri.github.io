-- description: Published season totals that credit a mid-season mover's whole year to the club with fewer of the minutes.
-- grain: competition, season, player_id
WITH clubs AS (
  SELECT competition, season, player_id, player_name, team_id, team_name, minutes, goals,
         sum(minutes) OVER p AS all_minutes, sum(goals) OVER p AS all_goals,
         row_number() OVER (p ORDER BY minutes DESC) AS by_minutes
  FROM gold.player_seasons
  WINDOW p AS (PARTITION BY competition, season, player_id)
)
SELECT
  l.competition, l.season, l.player_id, l.player_name,
  l.team_name AS listed_club, l.minutes AS minutes_there, l.goals AS goals_there,
  b.team_name AS main_club, b.minutes AS minutes_at_main, b.goals AS goals_at_main,
  p.minutes AS published_minutes, p.goals AS published_goals
FROM silver.player_seasons_published p
JOIN clubs l ON l.competition = p.competition AND l.season = p.season AND l.player_id = p.player_id AND l.team_id = p.team_id
JOIN clubs b ON b.competition = p.competition AND b.season = p.season AND b.player_id = p.player_id AND b.by_minutes = 1
WHERE b.team_id <> l.team_id AND p.minutes = l.all_minutes
