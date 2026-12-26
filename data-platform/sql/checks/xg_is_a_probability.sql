-- title: xG is above 0 and below 1
-- kind: range
-- severity: error
SELECT shot_id, xg FROM silver.shots WHERE xg <= 0 OR xg >= 1
