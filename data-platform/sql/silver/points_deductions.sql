-- description: Points taken off a club by its league.
-- grain: competition, season, team_id
-- The competition files know about this season's. Two from 2023-24 are missing there and added by hand: the
-- Premier League took 8 points from Everton and 4 from Nottingham Forest.
WITH seasons AS (
  SELECT competition, record->'deductions' AS all_seasons, unnest(json_keys(record->'deductions')) AS season
  FROM bronze.competitions
  WHERE (record->'deductions') IS NOT NULL
), clubs AS (
  SELECT competition, season, json_extract(all_seasons, '$."' || season || '"') AS by_club FROM seasons
), named AS (
  SELECT competition, season, by_club, unnest(json_keys(by_club)) AS club_name FROM clubs
), all_ AS (
  SELECT competition, season, club_name, json_extract(by_club, '$."' || club_name || '"')::INTEGER AS points,
         'competition file' AS source FROM named
  UNION ALL
  SELECT * FROM (VALUES ('epl', '2023-24', 'Everton', 8, 'by hand'), ('epl', '2023-24', 'Nottingham Forest', 4, 'by hand'))
)
SELECT a.competition, a.season, t.team_id, a.points, a.source
FROM all_ a
JOIN silver.team_names t ON t.source_name = a.club_name
