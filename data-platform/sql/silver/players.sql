-- description: One row per player, with the latest spelling of the name.
-- grain: player_id
SELECT
  a.player_id,
  first(a.source_name ORDER BY m.match_date DESC, a.source_name) AS player_name,
  count(DISTINCT a.source_name)             AS spellings,
  count(*)                                  AS appearances,
  sum(a.minutes)                            AS minutes,
  mode(a.position) FILTER (WHERE a.started) AS usual_position,
  min(m.match_date) AS first_match, max(m.match_date) AS last_match
FROM silver.appearances a
JOIN silver.matches m USING (match_id)
GROUP BY a.player_id
