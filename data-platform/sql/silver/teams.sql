-- description: One row per club, whatever the files call it.
-- grain: team_id
SELECT
  team_id,
  -- the display name: a spelling that came with the club id, then the latest, then the one with its accents
  first(source_name ORDER BY matched_by = 'club id' DESC, last_season DESC,
                             source_name <> strip_accents(source_name) DESC, source_name)  AS team_name,
  count(*)                                                                                 AS spellings,
  list(source_name ORDER BY source_name)                                                   AS all_names
FROM silver.team_names
GROUP BY team_id
