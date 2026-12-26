-- title: A match's published xG equals the sum of its shots
-- kind: reconcile
-- severity: error
SELECT t.match_id, t.team_id, round(t.xg_for, 3) AS from_shots, p.xg AS published
FROM gold.team_matches t
JOIN (SELECT match_id, home_team_id AS team_id, published_home_xg AS xg FROM silver.matches
      UNION ALL SELECT match_id, away_team_id, published_away_xg FROM silver.matches) p USING (match_id, team_id)
WHERE t.has_events AND abs(t.xg_for - p.xg) > 0.02
