-- description: What the warehouse holds, per competition: the counts used on the site.
-- grain: competition
WITH m AS (
  SELECT competition, count(DISTINCT season) AS seasons, count(*) AS fixtures, count(*) FILTER (WHERE played) AS matches_played,
         count(*) FILTER (WHERE has_events) AS matches_with_events, count(*) FILTER (WHERE awarded) AS awarded,
         min(match_date) FILTER (WHERE played) AS first_match, max(match_date) FILTER (WHERE played) AS last_match
  FROM silver.matches GROUP BY competition
), s AS (SELECT competition, count(*) AS shots, sum(xg) AS xg FROM silver.shots GROUP BY competition),
   g AS (SELECT competition, count(*) AS goals, count(*) FILTER (WHERE own_goal) AS own_goals FROM silver.goals GROUP BY competition),
   a AS (SELECT competition, count(*) AS appearances, count(DISTINCT player_id) AS players FROM silver.appearances GROUP BY competition),
   p AS (SELECT competition, count(*) AS passes FROM bronze.match_passes GROUP BY competition),
   t AS (SELECT competition, count(DISTINCT team_id) AS clubs FROM (
           SELECT competition, home_team_id AS team_id FROM silver.matches UNION ALL SELECT competition, away_team_id FROM silver.matches)
         GROUP BY competition)
SELECT m.*, t.clubs, a.players, a.appearances, s.shots, s.xg, g.goals, g.own_goals, p.passes
FROM m JOIN s USING (competition) JOIN g USING (competition) JOIN a USING (competition) JOIN p USING (competition) JOIN t USING (competition)
