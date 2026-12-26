-- title: Every match appears once
-- kind: unique
-- severity: error
SELECT match_id, count(*) AS copies FROM silver.matches GROUP BY match_id HAVING count(*) > 1
