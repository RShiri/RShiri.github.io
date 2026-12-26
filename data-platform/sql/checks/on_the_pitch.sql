-- title: Shots and passes are inside the pitch
-- kind: range
-- severity: error
SELECT 'shot' AS event, match_id, x, y FROM silver.shots WHERE x NOT BETWEEN 0 AND 100 OR y NOT BETWEEN 0 AND 100
UNION ALL
SELECT 'pass', match_id, x, y FROM silver.passes
WHERE x NOT BETWEEN 0 AND 100 OR y NOT BETWEEN 0 AND 100 OR end_x NOT BETWEEN 0 AND 100 OR end_y NOT BETWEEN 0 AND 100
