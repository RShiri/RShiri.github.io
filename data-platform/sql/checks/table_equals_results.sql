-- title: The published table equals the results
-- kind: reconcile
-- severity: warn
-- known: 2
-- finding: 440 of 442 rows are equal. The other two are the Premier League of 2023-24, where the published table leaves out the points taken from Everton (8) and Nottingham Forest (4). The warehouse takes them off.
SELECT competition, season, t.team_name, t.points, p.points AS published, t.goals_for, p.goals_for AS published_gf
FROM gold.team_seasons t FULL JOIN silver.standings_published p USING (competition, season, team_id)
WHERE t.points IS DISTINCT FROM p.points OR t.played IS DISTINCT FROM p.played
   OR t.goals_for IS DISTINCT FROM p.goals_for OR t.goals_against IS DISTINCT FROM p.goals_against
