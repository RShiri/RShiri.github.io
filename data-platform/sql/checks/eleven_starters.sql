-- title: Eleven players start for each side
-- kind: business rule
-- severity: error
SELECT match_id, side, count(*) FILTER (WHERE started) AS starters
FROM silver.appearances GROUP BY ALL HAVING starters <> 11
