-- title: No two clubs have nearly the same name
-- kind: entity
-- severity: error
-- One name inside the other as whole words: Milan and AC Milan. This check found the three aliases in silver.team_aliases.
SELECT a.team_name, b.team_name AS other FROM silver.teams a JOIN silver.teams b ON a.team_id <> b.team_id
WHERE ' ' || lower(strip_accents(b.team_name)) || ' ' LIKE '% ' || lower(strip_accents(a.team_name)) || ' %'
