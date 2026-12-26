-- description: Every spelling of a club found in the files, mapped to one team_id.
-- grain: source spelling
-- The FotMob club id is the identity when a file has it. Results-only seasons have no id: their names are
-- matched to a known spelling without accents and case, then to silver.team_aliases, and get an id of their own
-- when nothing matches.
WITH sides AS (
  SELECT competition, season, record->>'home' AS source_name, record->>'home_id' AS fotmob_id FROM bronze.season_matches
  UNION ALL
  SELECT competition, season, record->>'away', record->>'away_id' FROM bronze.season_matches
), named AS (
  SELECT source_name, lower(strip_accents(source_name)) AS folded,
         max(fotmob_id) AS fotmob_id, max(season) AS last_season, count(*) AS uses
  FROM sides WHERE source_name IS NOT NULL
  GROUP BY ALL
), known AS (
  SELECT folded, max(fotmob_id) AS fotmob_id FROM named WHERE fotmob_id IS NOT NULL GROUP BY folded
), aliased AS (
  SELECT a.source_name, n.fotmob_id FROM silver.team_aliases a JOIN named n ON n.source_name = a.same_as
), resolved AS (
  SELECT n.*, coalesce(n.fotmob_id, k.fotmob_id, a.fotmob_id) AS club_id,
         CASE WHEN n.fotmob_id IS NOT NULL THEN 'club id'
              WHEN k.fotmob_id IS NOT NULL THEN 'name without accents'
              WHEN a.fotmob_id IS NOT NULL THEN 'alias by hand'
              ELSE 'name only' END AS matched_by
  FROM named n
  LEFT JOIN known k USING (folded)
  LEFT JOIN aliased a USING (source_name)
)
SELECT
  source_name,
  CASE WHEN club_id IS NOT NULL THEN 'fm:' || club_id ELSE 'nm:' || replace(folded, ' ', '_') END AS team_id,
  matched_by, last_season, uses
FROM resolved
