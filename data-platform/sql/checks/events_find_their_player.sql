-- title: Every shot, goal and pass finds its player in the line-up
-- kind: foreign key
-- severity: error
SELECT 'shot' AS event, match_id, count(*) AS rows_ FROM silver.shots WHERE player_id IS NULL GROUP BY ALL
UNION ALL
SELECT 'goal', match_id, count(*) FROM silver.goals WHERE scorer_id IS NULL GROUP BY ALL
UNION ALL
SELECT 'pass', match_id, count(*) FROM silver.passes WHERE player_id IS NULL GROUP BY ALL
