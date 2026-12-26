-- title: A photo id belongs to one player
-- kind: entity
-- severity: warn
-- known: 3
-- finding: Three pairs share a photo, such as Andrey Santos and Danilo Santos, because photos were matched by name. That is why a photo id is the last step when a line-up name is matched to a player.
SELECT photo_id, list(DISTINCT player_name ORDER BY player_name) AS players FROM silver.player_seasons_published
WHERE photo_id IS NOT NULL GROUP BY photo_id, left(player_id, 3) HAVING count(DISTINCT player_id) > 1
