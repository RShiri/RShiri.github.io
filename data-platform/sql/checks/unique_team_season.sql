-- title: A club has one row per season
-- kind: unique
-- severity: error
SELECT competition, season, team_id, count(*) AS copies
FROM gold.team_seasons GROUP BY ALL HAVING count(*) > 1
