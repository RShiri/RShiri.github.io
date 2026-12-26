-- description: Goals against expected goals per player over every season, without penalties.
-- grain: player_id
-- `z` asks how far the total is from what the chances promised, in standard deviations, if every shot were a
-- coin with its xG as the odds. Under 2 is ordinary luck.
SELECT
  s.player_id, p.player_name, p.appearances, p.minutes,
  count(*)                                                                      AS shots,
  count(*) FILTER (WHERE s.is_goal)                                             AS goals,
  sum(s.xg)                                                                     AS xg,
  count(*) FILTER (WHERE s.is_goal) - sum(s.xg)                                 AS goals_above_xg,
  (count(*) FILTER (WHERE s.is_goal) - sum(s.xg)) / sqrt(sum(s.xg * (1 - s.xg))) AS z,
  bool_and(c.comparable)                                                        AS comparable
FROM silver.shots s
JOIN silver.players p USING (player_id)
JOIN silver.competitions c USING (competition)
WHERE s.phase <> 'penalty'
GROUP BY ALL
