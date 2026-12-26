-- description: A player's season at one club, counted from the matches (a mid-season move gives two rows).
-- grain: competition, season, team_id, player_id
WITH lines AS (
  SELECT competition, season, team_id, player_id, count(*) AS matches, sum(minutes)::INTEGER AS minutes,
         sum(goals)::INTEGER AS goals, sum(xg) AS xg, sum(xa) AS xa
  FROM silver.appearances GROUP BY ALL
), shots AS (
  SELECT competition, season, team_id, player_id, count(*) AS shots,
         count(*) FILTER (WHERE is_goal AND phase <> 'penalty') AS np_goals,
         sum(xg) FILTER (WHERE phase <> 'penalty') AS np_xg
  FROM silver.shots GROUP BY ALL
), passes AS (
  SELECT m.competition, m.season, p.team_id, p.player_id,
         count(*) AS passes, count(*) FILTER (WHERE into_box) AS passes_into_box,
         count(*) FILTER (WHERE progressive AND completed) AS progressive_passes, count(*) FILTER (WHERE key_pass) AS key_passes
  FROM silver.passes p JOIN silver.matches m USING (match_id) GROUP BY ALL
)
SELECT
  l.competition, l.season, l.team_id, t.team_name, l.player_id, n.player_name, l.matches, l.minutes, l.goals, l.xg, l.xa,
  coalesce(s.shots, 0) AS shots, coalesce(s.np_goals, 0) AS np_goals, coalesce(s.np_xg, 0) AS np_xg,
  coalesce(p.passes, 0) AS passes, coalesce(p.passes_into_box, 0) AS passes_into_box,
  coalesce(p.progressive_passes, 0) AS progressive_passes, coalesce(p.key_passes, 0) AS key_passes
FROM lines l
JOIN silver.teams t USING (team_id)
JOIN silver.players n USING (player_id)
LEFT JOIN shots  s USING (competition, season, team_id, player_id)
LEFT JOIN passes p USING (competition, season, team_id, player_id)
