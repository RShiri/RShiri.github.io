-- description: One row per goal, own goals included. The team is the one that gains from it.
-- grain: goal_id
-- The scorer of an own goal is looked up in the other side's line-up.
SELECT
  g.match_id || '-' || g.row_no                                     AS goal_id,
  g.match_id, m.competition, m.season, g.record->>'team'            AS side,
  CASE g.record->>'team' WHEN 'home' THEN m.home_team_id ELSE m.away_team_id END AS team_id,
  (g.record->>'min')::INTEGER                                       AS minute,
  a.player_id                                                       AS scorer_id,
  g.record->>'scorer'                                               AS scorer_name,
  (g.record->>'own')::BOOLEAN                                       AS own_goal,
  (g.record->>'pen')::BOOLEAN                                       AS penalty
FROM bronze.match_goals g
JOIN silver.matches m USING (match_id, competition)
LEFT JOIN silver.appearances a
       ON a.match_id = g.match_id AND a.source_name = (g.record->>'scorer')
      AND (a.side = (g.record->>'team')) <> (g.record->>'own')::BOOLEAN
