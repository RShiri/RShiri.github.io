-- description: One row per shot: who, where, when, the chance (xG) and what came of it.
-- grain: shot_id
-- Own goals are not shots; they are in silver.goals. x and y are per cent of the pitch, attacking towards x = 100.
SELECT
  s.match_id || '-' || s.row_no                                     AS shot_id,
  s.match_id, m.competition, m.season, s.record->>'team'            AS side,
  a.team_id,
  CASE s.record->>'team' WHEN 'home' THEN m.away_team_id ELSE m.home_team_id END AS opponent_id,
  a.player_id,
  (s.record->>'min')::INTEGER AS minute, (s.record->>'sec')::INTEGER AS second,
  (s.record->>'x')::DOUBLE AS x, (s.record->>'y')::DOUBLE AS y,
  round(sqrt(pow((100 - (s.record->>'x')::DOUBLE) * 1.05, 2) + pow((50 - (s.record->>'y')::DOUBLE) * 0.68, 2)), 1) AS distance_m,
  (s.record->>'xg')::DOUBLE                                         AS xg,
  (s.record->>'goal')::BOOLEAN                                      AS is_goal,
  (s.record->>'onTarget')::BOOLEAN                                  AS on_target,
  (s.record->>'blocked')::BOOLEAN                                   AS blocked,
  (s.record->>'big')::BOOLEAN                                       AS big_chance,
  nullif(s.record->>'body', 'Unknown')                              AS body_part,
  s.record->>'sit'                                                  AS source_situation,
  CASE s.record->>'sit' WHEN 'Penalty' THEN 'penalty'
                        WHEN 'Open Play' THEN 'open play' WHEN 'Fast Break' THEN 'open play'
                        ELSE 'set piece' END                        AS phase
FROM bronze.match_shots s
JOIN silver.matches m USING (match_id, competition)
LEFT JOIN silver.appearances a
       ON a.match_id = s.match_id AND a.side = (s.record->>'team') AND a.source_name = (s.record->>'player')
