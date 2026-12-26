-- title: The score equals the goals counted
-- kind: reconcile
-- severity: warn
-- known: 5
-- finding: Four Champions League ties that went to extra time keep the score after 90 minutes: Inter 4-3 Barcelona is stored as 3-3. The fifth, Hapoel Petah Tikva 0-3 Maccabi Netanya, has a result but no line-up and no events. It looks like an awarded win, so it is flagged as one.
SELECT m.match_id, m.competition, m.season, h.team_name AS home, a.team_name AS away,
       m.home_goals || '-' || m.away_goals AS stored,
       count(g.goal_id) FILTER (WHERE g.side = 'home') || '-' || count(g.goal_id) FILTER (WHERE g.side = 'away') AS counted,
       m.extra_time
FROM silver.matches m
JOIN silver.teams h ON h.team_id = m.home_team_id
JOIN silver.teams a ON a.team_id = m.away_team_id
LEFT JOIN silver.goals g ON g.match_id = m.match_id
WHERE m.has_file
GROUP BY ALL HAVING stored <> counted
