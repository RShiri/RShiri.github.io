-- title: Who lives off set pieces this season?
-- answer: {r[0][club]} get {r[0][set_piece_share]}% of their xG from corners and free kicks. The average across the {r[0][clubs]} clubs is {r[0][average]}%.
-- note: Season 2026-27 so far, five leagues, penalties left out.
-- chart: club / set_piece_share
SELECT
  t.team_name                                       AS club,
  c.name                                            AS league,
  round(t.set_piece_xg_for, 1)                      AS set_piece_xg,
  round(t.np_xg_for, 1)                             AS all_xg,
  round(100 * t.set_piece_share, 1)                 AS set_piece_share,
  round(100 * sum(set_piece_xg_for) OVER () / sum(np_xg_for) OVER (), 1) AS average,
  count(*) OVER ()                                  AS clubs
FROM gold.team_seasons t
JOIN silver.competitions c USING (competition)
WHERE t.season = '2026-27' AND c.comparable AND NOT c.is_cup
ORDER BY set_piece_share DESC
LIMIT 12
