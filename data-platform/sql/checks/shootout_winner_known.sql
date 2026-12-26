-- title: A tie decided on penalties says so in the fixture list
-- kind: completeness
-- severity: warn
-- known: 3
-- finding: Three ties, the 2026 final among them. The fixture list has no penalty score for them, the match files do, so the warehouse reads it from there.
SELECT m.match_id, m.season, h.team_name AS home, a.team_name AS away, m.home_pens || '-' || m.away_pens AS penalties
FROM silver.matches m
JOIN bronze.season_matches s ON (s.record->>'id') = m.match_id
JOIN silver.teams h ON h.team_id = m.home_team_id
JOIN silver.teams a ON a.team_id = m.away_team_id
WHERE m.home_pens IS NOT NULL AND (s.record->>'pens') IS NULL
