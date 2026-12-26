-- title: How often does the side with the better chances win?
-- answer: With an edge under 0.5 xG it wins only {r[0][won]}% of the time. With 2 xG or more it wins {r[4][won]}%, and still loses {r[4][lost]}%.
-- note: Every match with events except Ligat HaAl, by the gap in xG between the two sides.
-- chart: xg_margin / won
WITH better AS (
  SELECT xg_for - xg_against AS margin, points
  FROM gold.team_matches m
  JOIN silver.competitions c USING (competition)
  WHERE m.has_events AND c.comparable AND xg_for > xg_against
), banded AS (
  SELECT *, least(floor(margin / 0.5), 4) AS band FROM better
)
SELECT
  CASE band WHEN 0 THEN 'under 0.5' WHEN 1 THEN '0.5 to 1.0' WHEN 2 THEN '1.0 to 1.5'
            WHEN 3 THEN '1.5 to 2.0' ELSE '2.0 or more' END       AS xg_margin,
  count(*)                                                       AS matches,
  round(100 * avg((points = 3)::INTEGER))::INTEGER               AS won,
  round(100 * avg((points = 1)::INTEGER))::INTEGER               AS drawn,
  round(100 * avg((points = 0)::INTEGER))::INTEGER               AS lost
FROM banded
GROUP BY band
ORDER BY band
