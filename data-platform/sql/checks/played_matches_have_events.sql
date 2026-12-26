-- title: Every played match has its events
-- kind: completeness
-- severity: warn
-- known: 251
-- finding: The Champions League seasons 2022-23 and 2023-24 were collected as results only (250 matches). The other one is a 3-0 in Ligat HaAl with no line-up, most likely awarded. They count for tables and are left out of everything built on shots.
SELECT competition, season, match_id, home_goals || '-' || away_goals AS score
FROM silver.matches WHERE played AND NOT has_events
