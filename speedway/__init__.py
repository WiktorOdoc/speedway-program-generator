from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LOGO_DIR = ROOT / "cache" / "logos"

# For testing: a date such as "2027-04-19" to use instead of the computer's.
# Leave it empty otherwise.
DATE_OVERRIDE = ""


def today() -> date:
    """Use this rather than date.today(), so that DATE_OVERRIDE applies."""
    return date.fromisoformat(DATE_OVERRIDE) if DATE_OVERRIDE else date.today()
