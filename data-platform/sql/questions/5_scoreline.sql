-- title: How does the scoreline change a team's shooting?
-- answer: Behind, a team shoots most: {r[2][shots_per_90]} times per 90 minutes, against {r[0][shots_per_90]} when ahead. But its shots are worse, {r[2][xg_per_shot]:.3f} xG each against {r[0][xg_per_shot]:.3f}, so the side that leads still creates more.
-- note: Better sides are ahead more often, so part of this is who leads and not the score itself.
-- chart: state / shots_per_90
SELECT
  g.state,
  sum(minutes)                                       AS minutes,
  sum(shots)                                         AS shots,
  round(90 * sum(shots) / sum(minutes), 1)           AS shots_per_90,
  round(sum(xg) / sum(shots), 3)                     AS xg_per_shot,
  round(90 * sum(xg) / sum(minutes), 2)              AS xg_per_90,
  round(90 * sum(goals) / sum(minutes), 2)           AS goals_per_90
FROM gold.game_states g
JOIN silver.competitions c USING (competition)
WHERE c.comparable
GROUP BY g.state
ORDER BY CASE g.state WHEN 'ahead' THEN 1 WHEN 'level' THEN 2 ELSE 3 END
