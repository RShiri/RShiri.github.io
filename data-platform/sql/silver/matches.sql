-- description: One row per fixture: who, when, the score, and whether its events were collected.
-- grain: match_id
-- The date is the kick-off's: the date inside a match file can be weeks off (see the check match_file_date).
-- The score is the one the fixture list publishes, which for a cup tie is the score after 90 minutes.
WITH files AS (
  SELECT match_id, competition, record->>'date' AS file_date, record->>'stage' AS file_stage,
         (record->>'maxMin')::INTEGER AS last_minute,
         (record->'home'->>'pens')::INTEGER AS home_pens, (record->'away'->>'pens')::INTEGER AS away_pens
  FROM bronze.match_headers
), events AS (
  SELECT match_id, count(*) AS shots FROM bronze.match_shots GROUP BY match_id
), rows_ AS (
  SELECT *, row_number() OVER (PARTITION BY competition, record->>'id' ORDER BY season DESC, row_no) AS copy
  FROM bronze.season_matches
)
SELECT
  r.record->>'id'                                                 AS match_id,
  r.competition, r.season,
  coalesce(r.record->>'stage', 'league')                          AS stage,
  coalesce(r.record->>'stage', 'league') IN ('league', 'group')   AS counts_for_table,
  (r.record->>'matchday')::INTEGER                                AS matchday,
  timezone('UTC', nullif(r.record->>'kickoff', '')::TIMESTAMPTZ)   AS kickoff_utc,
  coalesce(timezone('UTC', nullif(r.record->>'kickoff', '')::TIMESTAMPTZ), (r.record->>'date')::TIMESTAMP)::DATE AS match_date,
  f.file_date::DATE                                               AS file_date,
  f.file_stage,
  h.team_id AS home_team_id, a.team_id AS away_team_id,
  (r.record->>'played')::BOOLEAN                                  AS played,
  (r.record->>'hs')::INTEGER                                      AS home_goals,
  (r.record->>'as')::INTEGER                                      AS away_goals,
  coalesce((r.record->>'aet')::BOOLEAN, false)                    AS extra_time,
  f.home_pens, f.away_pens,
  f.match_id IS NOT NULL                                          AS has_file,
  -- a result with a file and no shot by either side: most likely decided off the pitch
  f.match_id IS NOT NULL AND e.shots IS NULL                      AS awarded,
  coalesce(e.shots, 0) > 0                                        AS has_events,
  f.last_minute,
  (r.record->>'ppda_home')::DOUBLE                                AS home_ppda,
  (r.record->>'ppda_away')::DOUBLE                                AS away_ppda,
  (r.record->>'xg_home')::DOUBLE                                  AS published_home_xg,
  (r.record->>'xg_away')::DOUBLE                                  AS published_away_xg,
  (r.record->'stats'->'shots'->>0)::INTEGER                       AS published_home_shots,
  (r.record->'stats'->'shots'->>1)::INTEGER                       AS published_away_shots,
  coalesce((r.record->'sources')::VARCHAR[], [])                  AS sources
FROM rows_ r
JOIN silver.team_names h ON h.source_name = (r.record->>'home')
JOIN silver.team_names a ON a.source_name = (r.record->>'away')
LEFT JOIN files f  ON f.match_id = (r.record->>'id') AND f.competition = r.competition
LEFT JOIN events e ON e.match_id = (r.record->>'id')
WHERE r.copy = 1
