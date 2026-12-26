-- title: Matches and shots have every field they need
-- kind: not null
-- severity: error
SELECT 'match' AS record, match_id FROM silver.matches
WHERE match_date IS NULL OR home_team_id IS NULL OR away_team_id IS NULL OR played IS NULL OR (played AND (home_goals IS NULL OR away_goals IS NULL))
UNION ALL
SELECT 'shot', shot_id FROM silver.shots
WHERE xg IS NULL OR is_goal IS NULL OR minute IS NULL OR x IS NULL OR y IS NULL OR source_situation IS NULL
