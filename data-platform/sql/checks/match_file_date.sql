-- title: A match file has the date of its kick-off
-- kind: reconcile
-- severity: warn
-- known: 65
-- finding: Premier League 2025-26, matchdays 25 to 37: all ten files of a matchday carry the same date, the one planned for the round. Moved matches are up to 53 days off. The warehouse takes the date from the kick-off time instead.
SELECT match_id, competition, season, matchday, file_date, match_date, date_diff('day', file_date, match_date) AS days_off
FROM silver.matches WHERE file_date <> match_date
ORDER BY abs(date_diff('day', file_date, match_date)) DESC
