-- description: One row per player per match, with the player resolved to one id.
-- grain: match_id, side, source_name
-- Line-ups carry a name and a photo, no player id. The id is looked up in four steps, strictest first, and the
-- step that worked is kept in matched_by. A photo id alone is the last resort: three photos belong to two players.
WITH lines AS (
  SELECT l.competition, m.season, l.match_id, l.record->>'team' AS side,
         CASE l.record->>'team' WHEN 'home' THEN m.home_team_id ELSE m.away_team_id END           AS team_id,
         l.record->>'name'                                                                        AS source_name,
         nullif(regexp_extract(l.record->>'photo', 'playerimages/(\d+)', 1), '')                  AS photo_id,
         CASE c.events_source WHEN 'sofascore' THEN 'ss:' ELSE 'ws:' END                          AS id_space,
         (l.record->>'starter')::BOOLEAN AS started, l.record->>'pos' AS position,
         (l.record->>'mins')::INTEGER AS minutes, (l.record->>'rating')::DOUBLE AS rating,
         (l.record->>'g')::INTEGER AS goals, (l.record->>'xg')::DOUBLE AS xg, (l.record->>'xa')::DOUBLE AS xa,
         (l.record->>'yc')::INTEGER AS yellow_cards, (l.record->>'rc')::INTEGER AS red_cards
  FROM bronze.match_lineups l
  JOIN silver.matches m USING (match_id, competition)
  JOIN silver.competitions c USING (competition)
), by_season_name AS (                                            -- one player only with that name in the season
  SELECT competition, season, player_name, min(player_id) AS player_id
  FROM silver.player_seasons_published GROUP BY ALL HAVING count(DISTINCT player_id) = 1
), by_photo AS (                                                  -- one player only with that photo
  SELECT photo_id, left(player_id, 3) AS id_space, min(player_id) AS player_id
  FROM silver.player_seasons_published WHERE photo_id IS NOT NULL
  GROUP BY ALL HAVING count(DISTINCT player_id) = 1
)
SELECT
  l.* EXCLUDE (id_space),
  coalesce(a.player_id, b.player_id, c.player_id,
           l.id_space || 'name:' || lower(strip_accents(l.source_name)))                          AS player_id,
  CASE WHEN a.player_id IS NOT NULL THEN '1 name and club'
       WHEN b.player_id IS NOT NULL THEN '2 name in the season'
       WHEN c.player_id IS NOT NULL THEN '3 photo'
       ELSE '4 not found' END                                                                     AS matched_by
FROM lines l
LEFT JOIN silver.player_seasons_published a
       ON a.competition = l.competition AND a.season = l.season AND a.team_id = l.team_id AND a.player_name = l.source_name
LEFT JOIN by_season_name b
       ON b.competition = l.competition AND b.season = l.season AND b.player_name = l.source_name
LEFT JOIN by_photo c ON c.photo_id = l.photo_id AND c.id_space = l.id_space
