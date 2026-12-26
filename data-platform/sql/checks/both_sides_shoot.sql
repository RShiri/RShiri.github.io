-- title: Both sides have at least one shot
-- kind: business rule
-- severity: warn
-- known: 1
-- finding: Barcelona 4-0 Real Sociedad, March 2025: 33 shots to 0. The other counts of the match agree (0 shots, 1 touch in the box), so this is a real match and not missing data.
SELECT t.match_id, t.competition, t.season, n.team_name AS team, o.team_name AS opponent, t.shots, t.shots_against
FROM gold.team_matches t
JOIN silver.teams n USING (team_id)
JOIN silver.teams o ON o.team_id = t.opponent_id
WHERE t.has_events AND t.shots = 0
