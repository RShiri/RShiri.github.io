-- title: The season file and the match files hold the same shots
-- kind: reconcile
-- severity: error
WITH a AS (SELECT competition, season, count(*) AS n, round(sum((record->>'xg')::DOUBLE), 2) AS xg FROM bronze.season_shots GROUP BY ALL),
     b AS (SELECT competition, season, count(*) AS n, round(sum(xg), 2) AS xg FROM silver.shots GROUP BY ALL)
SELECT competition, season, a.n AS season_file, b.n AS match_files, a.xg AS season_xg, b.xg AS match_xg
FROM a FULL JOIN b USING (competition, season) WHERE a.n IS DISTINCT FROM b.n OR abs(a.xg - b.xg) > 0.05
