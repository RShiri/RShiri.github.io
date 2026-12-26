-- title: Minutes, ratings and pressing are in range
-- kind: range
-- severity: error
SELECT 'appearance' AS record, match_id, minutes AS value FROM silver.appearances a
WHERE minutes < 0 OR minutes > (SELECT last_minute FROM silver.matches m WHERE m.match_id = a.match_id)
UNION ALL
SELECT 'rating', match_id, rating FROM silver.appearances WHERE rating NOT BETWEEN 0 AND 10
UNION ALL
SELECT 'ppda', match_id, ppda FROM gold.team_matches WHERE ppda <= 0 OR ppda > 100
