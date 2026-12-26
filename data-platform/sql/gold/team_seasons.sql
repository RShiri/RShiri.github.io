-- description: The table rebuilt from results, next to what each side created and allowed.
-- grain: competition, season, team_id
-- Level on points is ordered by goal difference. La Liga and Serie A use the games between the clubs first,
-- so a place can differ there; points and goals cannot.
WITH totals AS (
  SELECT competition, season, team_id, count(*) AS played, sum(points)::INTEGER AS points_won,
         sum(goals_for)::INTEGER AS goals_for, sum(goals_against)::INTEGER AS goals_against,
         count(*) FILTER (WHERE has_events) AS matches_with_events,
         sum(xg_for) AS xg_for, sum(xg_against) AS xg_against,
         sum(np_xg_for) AS np_xg_for, sum(set_piece_xg_for) AS set_piece_xg_for,
         avg(ppda) AS ppda
  FROM gold.team_matches WHERE counts_for_table GROUP BY ALL
)
SELECT
  t.competition, t.season, t.team_id, n.team_name, t.played,
  t.points_won - coalesce(d.points, 0)                       AS points,
  coalesce(d.points, 0)                                      AS deducted,
  rank() OVER (PARTITION BY t.competition, t.season
               ORDER BY t.points_won - coalesce(d.points, 0) DESC, goals_for - goals_against DESC, goals_for DESC) AS place,
  goals_for, goals_against, matches_with_events,
  xg_for, xg_against, xg_for - xg_against                    AS xg_difference,
  np_xg_for, set_piece_xg_for,
  set_piece_xg_for / nullif(np_xg_for, 0)                    AS set_piece_share,
  ppda
FROM totals t
JOIN silver.teams n USING (team_id)
LEFT JOIN silver.points_deductions d USING (competition, season, team_id)
