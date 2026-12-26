-- What a position does in a league, and what it does at one club. Totals, so a player can be taken out of his own club's.
CREATE OR REPLACE TABLE league_level AS
SELECT starts_at, league, pos, sum(n90) AS n90,
       sum(shots) AS shots, sum(key_passes) AS key_passes, sum(dribbles) AS dribbles, sum(passes) AS passes,
       sum(interceptions) AS interceptions, sum(aerials_won) AS aerials_won, sum(clearances) AS clearances
FROM spells GROUP BY ALL;

CREATE OR REPLACE TABLE club_level AS
SELECT starts_at, team_id, league, pos, sum(n90) AS n90,
       sum(shots) AS shots, sum(key_passes) AS key_passes, sum(dribbles) AS dribbles, sum(passes) AS passes,
       sum(interceptions) AS interceptions, sum(aerials_won) AS aerials_won, sum(clearances) AS clearances
FROM spells GROUP BY ALL;
