-- title: Both clubs of a match are in the club table
-- kind: foreign key
-- severity: error
SELECT m.match_id, m.home_team_id, m.away_team_id FROM silver.matches m
WHERE NOT EXISTS (SELECT 1 FROM silver.teams t WHERE t.team_id = m.home_team_id)
   OR NOT EXISTS (SELECT 1 FROM silver.teams t WHERE t.team_id = m.away_team_id)
