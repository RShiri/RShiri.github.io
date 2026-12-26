-- description: One row per competition, with where its match events come from.
-- grain: competition
-- Ligat HaAl is flagged: its events come from another source (Sofascore, saved by hand) with no order of play,
-- so its numbers are kept and checked here but left out of rankings that mix competitions.
SELECT
  record->>'key'                                        AS competition,
  record->>'name'                                       AS name,
  record->>'country'                                    AS country,
  coalesce(record->>'format', 'round_robin') = 'cup'    AS is_cup,
  coalesce(record->>'events_source', 'whoscored')       AS events_source,
  coalesce((record->>'cross')::BOOLEAN, true)           AS comparable,
  (record->>'fotmob_id')::INTEGER                       AS fotmob_id
FROM bronze.competitions
