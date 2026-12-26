-- title: A season total sits at the club the player played for most
-- kind: reconcile
-- severity: warn
-- known: 74
-- finding: Past seasons keep one row for a player who moved, sometimes under the old club: Cole Palmer's 22 goals for Chelsea in 2023-24 are listed under Manchester City, where he played 19 minutes. gold.player_seasons counts from the line-ups and splits the season by club.
SELECT competition, season, player_name, listed_club, minutes_there, main_club, minutes_at_main, published_goals
FROM gold.season_totals_at_wrong_club ORDER BY published_goals DESC, minutes_at_main DESC
