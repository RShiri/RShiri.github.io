-- title: Every line-up name finds a player id
-- kind: entity
-- severity: warn
-- known: 4
-- finding: Four players in 14 line-ups of 134,979 have no match in the season totals. They keep an id made from their name.
SELECT player_id, source_name, competition, season, count(*) AS line_ups FROM silver.appearances
WHERE matched_by = '4 not found' GROUP BY ALL
