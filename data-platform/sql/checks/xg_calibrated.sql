-- title: Goals are within 2.5 standard deviations of xG
-- kind: model
-- severity: warn
-- known: 2
-- finding: Two of 17 competition seasons fall outside. Ligat HaAl 2026-27 scored 279 from 335 xG: its events come from another source, and the xG model was trained on La Liga, the Premier League and the World Cup. The Premier League 2026-27 scored 435 from 485.
SELECT competition, season, count(*) AS shots, count(*) FILTER (WHERE is_goal) AS goals, round(sum(xg), 1) AS xg,
       round((count(*) FILTER (WHERE is_goal) - sum(xg)) / sqrt(sum(xg * (1 - xg))), 2) AS z
FROM silver.shots GROUP BY ALL HAVING abs(z) > 2.5
