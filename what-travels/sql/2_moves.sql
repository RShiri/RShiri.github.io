-- Before and after: each spell with the player's latest earlier spell of 450 minutes or more.
-- "Moved" compares club ids and not names: FotMob spells some clubs two ways.
CREATE OR REPLACE TABLE pairs AS
WITH main AS (   -- one spell per player and start date: the one with most minutes
    SELECT * FROM spells
    QUALIFY row_number() OVER (PARTITION BY player_id, starts_at ORDER BY n90 DESC, league) = 1
)
SELECT
    b.player_id, b.name, b.pos, b.age, b.n90 AS n90_a, a.n90 AS n90_b,
    b.starts_at AS from_start, a.starts_at AS to_start,
    b.league AS league_a, a.league AS league_b, b.team AS team_a, a.team AS team_b,
    b.team_id AS team_id_a, a.team_id AS team_id_b,
    b.team_id <> a.team_id AS moved, b.league <> a.league AS new_league,
    b.shots AS shots_a, a.shots AS shots_b, b.key_passes AS key_passes_a, a.key_passes AS key_passes_b,
    b.dribbles AS dribbles_a, a.dribbles AS dribbles_b, b.passes AS passes_a, a.passes AS passes_b,
    b.interceptions AS interceptions_a, a.interceptions AS interceptions_b,
    b.aerials_won AS aerials_won_a, a.aerials_won AS aerials_won_b,
    b.clearances AS clearances_a, a.clearances AS clearances_b
FROM main a JOIN main b
  ON a.player_id = b.player_id AND b.starts_at < a.starts_at AND b.starts_at >= a.starts_at - 12
WHERE b.n90 >= 5
QUALIFY row_number() OVER (PARTITION BY a.player_id, a.starts_at ORDER BY b.starts_at DESC) = 1;
