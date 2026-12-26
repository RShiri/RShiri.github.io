-- description: Two rows per played match, one from each side: result, xG, shots, pressing.
-- grain: match_id, team_id
WITH sides AS (
  SELECT match_id, competition, season, counts_for_table, match_date, has_events, awarded, true AS home,
         home_team_id AS team_id, away_team_id AS opponent_id, home_goals AS goals_for, away_goals AS goals_against,
         home_ppda AS ppda, away_ppda AS opponent_ppda
  FROM silver.matches WHERE played
  UNION ALL
  SELECT match_id, competition, season, counts_for_table, match_date, has_events, awarded, false,
         away_team_id, home_team_id, away_goals, home_goals, away_ppda, home_ppda
  FROM silver.matches WHERE played
), shots AS (
  SELECT match_id, team_id, count(*) AS shots, sum(xg) AS xg,
         sum(xg) FILTER (WHERE phase <> 'penalty')   AS np_xg,
         sum(xg) FILTER (WHERE phase = 'set piece')  AS set_piece_xg,
         sum(xg) FILTER (WHERE phase = 'open play')  AS open_play_xg
  FROM silver.shots GROUP BY ALL
)
SELECT
  s.*,
  CASE WHEN goals_for > goals_against THEN 3 WHEN goals_for = goals_against THEN 1 ELSE 0 END AS points,
  -- a side with no shot in a match we have events for had 0 xG; without events it is unknown, not 0
  CASE WHEN has_events THEN coalesce(o.shots, 0) END        AS shots,
  CASE WHEN has_events THEN coalesce(d.shots, 0) END        AS shots_against,
  CASE WHEN has_events THEN coalesce(o.xg, 0) END           AS xg_for,
  CASE WHEN has_events THEN coalesce(d.xg, 0) END           AS xg_against,
  CASE WHEN has_events THEN coalesce(o.np_xg, 0) END        AS np_xg_for,
  CASE WHEN has_events THEN coalesce(d.np_xg, 0) END        AS np_xg_against,
  CASE WHEN has_events THEN coalesce(o.set_piece_xg, 0) END AS set_piece_xg_for,
  CASE WHEN has_events THEN coalesce(o.open_play_xg, 0) END AS open_play_xg_for
FROM sides s
LEFT JOIN shots o ON o.match_id = s.match_id AND o.team_id = s.team_id
LEFT JOIN shots d ON d.match_id = s.match_id AND d.team_id = s.opponent_id
