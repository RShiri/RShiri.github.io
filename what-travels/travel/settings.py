"""What is measured and where the lines are drawn. Everything here was fixed before the final test ran."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STINTS = ROOT.parent / "scout-finder" / "data" / "stints.csv"

# Only numbers that two suppliers count the same way (see suppliers.py). xG, xA and tackles did not pass.
METRICS = ["shots", "key_passes", "dribbles", "passes", "interceptions", "aerials_won", "clearances"]
POSITIONS = ["CB", "FB", "CM", "AM", "W", "FW"]
NO_HISTORY = {"ISR1"}                               # one season of data, so no past move to learn from: no forecast

TRAIN_UNTIL = 12 * 2025 + 7                        # in months. Last season the model may learn from: 2025-26
TEST_START = 12 * 2026 + 7                         # season 2026-27
CUT = "2026-10-14"                                  # FotMob data ends here; the final test starts the day after
MIN_AFTER_TRAIN = 5                                 # full matches played after the move, to learn from it
MIN_AFTER_TEST = 3                                  # and to be scored on it
