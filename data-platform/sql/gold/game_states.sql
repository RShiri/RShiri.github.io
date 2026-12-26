-- description: Time and shots of every side while ahead, level and behind.
-- grain: match_id, team_id, state
-- Every goal closes one stretch of the match and opens the next. A shot in the minute of a goal belongs to the
-- stretch before it. Matches whose goals do not add up to the published score (extra time) are left out.
WITH marks AS (
  SELECT match_id, minute, CASE side WHEN 'home' THEN 1 ELSE -1 END AS step FROM silver.goals
), stretches AS (
  SELECT m.match_id, m.last_minute, 0 AS from_minute, 0 AS lead_home, 0 AS n
  FROM silver.matches m WHERE m.has_events AND NOT m.extra_time
  UNION ALL
  SELECT k.match_id, m.last_minute, k.minute,
         sum(k.step) OVER w, row_number() OVER w
  FROM marks k JOIN silver.matches m USING (match_id) WHERE m.has_events AND NOT m.extra_time
  WINDOW w AS (PARTITION BY k.match_id ORDER BY k.minute, k.step ROWS UNBOUNDED PRECEDING)
), spans AS (
  SELECT match_id, from_minute, lead_home, n,
         lead(from_minute, 1, last_minute) OVER (PARTITION BY match_id ORDER BY n) AS to_minute
  FROM stretches
), sides AS (
  SELECT s.match_id, side, CASE side WHEN 'home' THEN m.home_team_id ELSE m.away_team_id END AS team_id,
         s.from_minute, s.to_minute, s.n, CASE side WHEN 'home' THEN s.lead_home ELSE -s.lead_home END AS lead
  FROM spans s JOIN silver.matches m USING (match_id) CROSS JOIN (VALUES ('home'), ('away')) v(side)
), shots AS (
  SELECT h.match_id, h.side, h.xg, h.is_goal,
         -- the last stretch that began before the shot
         (SELECT max(p.n) FROM spans p WHERE p.match_id = h.match_id AND (p.from_minute < h.minute OR p.n = 0)) AS n
  FROM silver.shots h
), counted AS (
  SELECT match_id, side, n, count(*) AS shots, sum(xg) AS xg, count(*) FILTER (WHERE is_goal) AS goals FROM shots GROUP BY ALL
)
SELECT
  s.match_id, m.competition, m.season, s.team_id,
  CASE WHEN lead > 0 THEN 'ahead' WHEN lead < 0 THEN 'behind' ELSE 'level' END AS state,
  sum(greatest(to_minute - from_minute, 0))::INTEGER AS minutes,
  coalesce(sum(c.shots), 0)::INTEGER AS shots, coalesce(sum(c.xg), 0) AS xg, coalesce(sum(c.goals), 0)::INTEGER AS goals
FROM sides s
JOIN silver.matches m USING (match_id)
LEFT JOIN counted c USING (match_id, side, n)
GROUP BY ALL
