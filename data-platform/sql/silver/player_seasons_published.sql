-- description: The season totals RSoccer publishes per player, typed. Used for player ids and to check our own totals.
-- grain: competition, season, club, player_id
SELECT
  p.competition, p.season, t.team_id,
  -- the prefix keeps two sources apart: nothing stops Sofascore and WhoScored from using the same number
  CASE c.events_source WHEN 'sofascore' THEN 'ss:' ELSE 'ws:' END || (p.record->>'pid')          AS player_id,
  p.record->>'name'                                                                              AS player_name,
  p.record->>'pos'                                                                               AS position,
  nullif(regexp_extract(p.record->>'photo', 'playerimages/(\d+)', 1), '')                        AS photo_id,
  (p.record->>'mp')::INTEGER AS matches, (p.record->>'mins')::INTEGER AS minutes,
  (p.record->>'g')::INTEGER  AS goals,   (p.record->>'shots')::INTEGER AS shots, (p.record->>'xg')::DOUBLE AS xg
FROM bronze.season_players p
JOIN silver.competitions c USING (competition)
LEFT JOIN silver.team_names t ON t.source_name = (p.record->>'team')
