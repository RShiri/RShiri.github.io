-- title: Every shot appears once
-- kind: unique
-- severity: error
SELECT match_id, side, player_id, minute, second, x, y, count(*) AS copies
FROM silver.shots GROUP BY ALL HAVING count(*) > 1
