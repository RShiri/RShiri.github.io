-- description: Three clubs whose names differ by more than accents, joined by hand.
-- grain: source spelling
-- Found by the check club_names_almost_equal: results-only Champions League seasons use another short name than
-- the later files, and have no club id to settle it.
SELECT * FROM (VALUES
  ('AC Milan',      'Milan'),
  ('Crvena Zvezda', 'FK Crvena Zvezda'),
  ('RB Salzburg',   'Salzburg')
) AS a(source_name, same_as)
