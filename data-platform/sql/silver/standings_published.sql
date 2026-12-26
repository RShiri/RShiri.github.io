-- description: The league table as RSoccer publishes it, to check the one we compute.
-- grain: competition, season, club
SELECT
  s.competition, s.season, t.team_id,
  (s.record->>'rank')::INTEGER AS rank, (s.record->>'P')::INTEGER AS played,
  (s.record->>'GF')::INTEGER AS goals_for, (s.record->>'GA')::INTEGER AS goals_against,
  (s.record->>'Pts')::INTEGER AS points
FROM bronze.season_standings s
LEFT JOIN silver.team_names t ON t.source_name = (s.record->>'team')
