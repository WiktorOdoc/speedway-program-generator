"""Scraper for IMP (Polish Championship) starting lists on speedwayimp.pl.

The site is built like the SEC one. The difference is that a rider's line ends
with their club rather than their country, as in "1. Jan Kowalski (Club)".
All riders are Polish, so the card shows the clubs, shortened to the town.
"""
from ..competitions import Competition
from ..models import IndividualMatch
from .sec import SecScraper, plain

# Stands in the list until the rider is chosen.
UNNAMED_WILD_CARD = "dzika karta"


def club_code(club: str) -> str:
    """The first three letters of the club's town, without Polish accents."""
    if plain(club) in ("", "tba"):
        return ""
    words = [
        word for word in club.split()
        if not plain(word).startswith(("wlkp", "wielkopolsk"))
    ]
    # The only town of two words. The site also writes it without the accent.
    if len(words) > 1 and plain(" ".join(words[-2:])) == "zielona gora":
        words.pop()
    # The town ends the club's name. `plain` leaves "ł", which has no accent to drop.
    return plain(words[-1])[:3].replace("ł", "l").upper() if words else ""


class ImpScraper(SecScraper):
    site = "speedwayimp.pl"
    hosts = ("speedwayimp.pl",)
    players_url = "https://speedwayimp.pl/players"

    def parse(self, page: str, competition: Competition) -> IndividualMatch:
        match = super().parse(page, competition)
        for rider in match.entrants:
            # The SEC parser leaves the text in brackets in `country`.
            rider.country = club_code(rider.country)
            if plain(rider.name) == UNNAMED_WILD_CARD:
                rider.name = ""
        return match
