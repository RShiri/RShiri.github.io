-- title: The published shot count equals the shots listed
-- kind: reconcile
-- severity: warn
-- known: 1
-- finding: Real Sociedad v Espanyol, August 2026: the summary says 18 home shots, the list has 17. One shot is missing from the list and the reason is not known yet.
SELECT match_id, competition, season, published_home_shots, published_away_shots,
       count(*) FILTER (WHERE side = 'home') AS home_listed, count(*) FILTER (WHERE side = 'away') AS away_listed
FROM silver.matches JOIN silver.shots USING (match_id, competition, season)
GROUP BY ALL HAVING home_listed <> published_home_shots OR away_listed <> published_away_shots
