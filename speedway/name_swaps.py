"""Custom rider names from data/name_swaps.txt, applied to loaded lineups."""
from . import DATA_DIR
from .errors import AppError
from .models import Match

SWAPS_FILE = DATA_DIR / "name_swaps.txt"


def _key(name: str) -> str:
    """Ignore capital letters and extra spaces when comparing names."""
    return " ".join(name.split()).casefold()


def parse_swaps(text: str) -> dict[str, str]:
    swaps = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        old, arrow, new = line.partition("->")
        if not (arrow and old.strip() and new.strip()):
            raise AppError("error_name_swaps", file=SWAPS_FILE.name, line=line)
        swaps[_key(old)] = new.strip()
    return swaps


def apply_name_swaps(match: Match) -> None:
    """Reads the file every time, so changes work without a restart."""
    if not SWAPS_FILE.exists():
        return
    swaps = parse_swaps(SWAPS_FILE.read_text(encoding="utf-8-sig"))
    for rider in match.riders:
        rider.name = swaps.get(_key(rider.name), rider.name)
