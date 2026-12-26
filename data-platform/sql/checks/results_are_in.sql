-- title: No match is more than three days late for a result
-- kind: freshness
-- severity: error
-- "Now" is the last day with a result, so the answer does not change with the day the check runs.
SELECT match_id, competition, match_date FROM silver.matches
WHERE NOT played AND match_date < (SELECT max(match_date) FROM silver.matches WHERE played) - 3
