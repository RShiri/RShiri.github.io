-- description: Chances grouped by their xG: how often they should go in, and how often they did.
-- grain: xg band
SELECT
  CASE WHEN xg < 0.05 THEN 0.00 WHEN xg < 0.10 THEN 0.05 WHEN xg < 0.20 THEN 0.10
       WHEN xg < 0.35 THEN 0.20 WHEN xg < 0.50 THEN 0.35 ELSE 0.50 END AS band_from,
  count(*) AS shots, count(*) FILTER (WHERE is_goal) AS goals, sum(xg) AS xg,
  avg(xg) AS expected_rate, avg(is_goal::INTEGER) AS actual_rate
FROM silver.shots WHERE phase <> 'penalty'
GROUP BY ALL
