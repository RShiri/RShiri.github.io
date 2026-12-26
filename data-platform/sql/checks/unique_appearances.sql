-- title: A player is in a line-up once
-- kind: unique
-- severity: error
SELECT match_id, player_id, count(*) AS copies, list(source_name) AS names
FROM silver.appearances GROUP BY ALL HAVING count(*) > 1
