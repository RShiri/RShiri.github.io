-- description: One row per pass, with the passer resolved to an id.
-- grain: match_id, pass_no
SELECT
  p.match_id, p.row_no AS pass_no, a.team_id, a.player_id, p."min"::SMALLINT AS minute,
  p.x::FLOAT AS x, p.y::FLOAT AS y, p.ex::FLOAT AS end_x, p.ey::FLOAT AS end_y,
  p.ok AS completed, p."key" AS key_pass, p.assist, p."cross" AS is_cross, p.through AS through_ball, p.prog AS progressive,
  -- completed inside the penalty area from outside it, corners left out (they start at the flag)
  p.ok AND p.ex >= 84.3 AND p.ey BETWEEN 20.4 AND 79.6
       AND NOT (p.x >= 84.3 AND p.y BETWEEN 20.4 AND 79.6)
       AND NOT (p.x >= 99 AND (p.y <= 1.5 OR p.y >= 98.5))          AS into_box
FROM bronze.match_passes p
LEFT JOIN silver.appearances a
       ON a.match_id = p.match_id AND a.side = p.team AND a.source_name = p.player
