-- title: The goal list equals goals among the shots plus own goals
-- kind: reconcile
-- severity: error
WITH a AS (SELECT match_id, team_id, count(*) FILTER (WHERE NOT own_goal) AS listed FROM silver.goals GROUP BY ALL),
     b AS (SELECT match_id, team_id, count(*) FILTER (WHERE is_goal) AS shot FROM silver.shots GROUP BY ALL)
SELECT match_id, team_id, coalesce(listed, 0) AS listed, coalesce(shot, 0) AS shot
FROM a FULL JOIN b USING (match_id, team_id) WHERE coalesce(listed, 0) <> coalesce(shot, 0)
