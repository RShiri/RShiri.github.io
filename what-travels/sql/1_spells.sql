-- One row per player, league and season, on one timeline.
-- FotMob labels the calendar seasons of Argentina and Brazil "2024-25" for 2024, so those start in January
-- and the others in August. Without this, a move from Brazil to Portugal looks like two clubs at once.
--
-- The club's id comes from its name (see travel/clubs.py): the one in the file used to lose its last digit. A club that is
-- in no list gets an id of its own, below zero.
CREATE OR REPLACE TABLE spells AS
SELECT
    player_id, name, league, season, s.team,
    coalesce(c.club_id, -1 - CAST(hash(strip_accents(s.team)) % 1000000 AS BIGINT)) AS team_id, pos_group AS pos, age, value_eur,
    12 * CAST(left(season, 4) AS INT) + CASE WHEN league IN ('ARG1', 'BRA1') THEN 0 ELSE 7 END AS starts_at,   -- in months
    minutes / 90.0 AS n90,
    shots, key_passes, dribbles, passes, interceptions, aerials_won, clearances
FROM read_csv_auto(getvariable('stints')) s
LEFT JOIN read_csv_auto(getvariable('clubs')) c ON c.team = strip_accents(s.team)
WHERE minutes > 0 AND pos_group IS NOT NULL AND pos_group <> 'GK' AND s.team IS NOT NULL;
