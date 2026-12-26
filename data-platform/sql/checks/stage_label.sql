-- title: League matches are not called a group stage
-- kind: business rule
-- severity: warn
-- known: 1552
-- finding: 1,552 La Liga files say "Group Stage", a default left by the program that wrote them. The stage is read from the fixture list instead.
SELECT match_id, competition, season, file_stage FROM silver.matches
WHERE file_stage = 'Group Stage' AND stage = 'league'
