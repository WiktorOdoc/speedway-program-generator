"""Scraper for SEC starting lists on speedwayeuro.com.

The lists are news posts with one rider per line, such as "5. Leon Madsen
(Denmark)". The riders' own numbers are on a separate page for each season. The
post mentions the date and town only in its text, so those are not read.
"""
import difflib
import html
import json
import re
import unicodedata

from .. import DATA_DIR
from ..competitions import Competition
from ..errors import AppError
from ..models import IndividualMatch, Rider
from .base import LineupScraper, download, split_url

POST_PATH = re.compile(r"^/posts/[^/]+/\d+/?$")
PUBLISHED = re.compile(r"\b\d{2}\.\d{2}\.(20\d{2}), \d{2}:\d{2}")
SEASON_LINK = r'href="({players_url}/\d+)"[^>]*>\s*{season}\s*<'
RIDER_LINE = re.compile(r"^(\d{1,2})\.\s*([^\W\d_][^(]*?)\s*(?:\(([^)]*)\)?.*)?$")  # ")" may be missing
PLAYER_FIRST_NAME = re.compile(r's-14">\s*([^<]+?)\s*<')
PLAYER_SURNAME = re.compile(r's-18">\s*([^<]+?)\s*<')
PLAYER_NUMBER = re.compile(r'rounded-circle[^>]*>\s*(\d+)\s*<')
MAIN_RIDERS = 16  # the rest are reserves
WILD_CARD_NUMBER = "16"


def page_lines(page: str) -> list[str]:
    """The visible text of a page, one item for each line or paragraph."""
    page = re.sub(r"<(script|style|noscript)\b.*?</\1>", "", page, flags=re.DOTALL)
    page = re.sub(r"\s+", " ", page)
    page = re.sub(r"</?(?:p|div|li|br|tr|h\d|ol|ul|table)\b[^>]*>", "\n", page)
    text = html.unescape(re.sub(r"<[^>]+>", "", page))
    # Invisible characters, which get into posts when text is pasted.
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return [line for line in (" ".join(raw.split()) for raw in text.split("\n")) if line]


def plain(name: str) -> str:
    """Lower case without accents: the site writes both Lebedevs and Ļebedevs."""
    letters = unicodedata.normalize("NFKD", name)
    return "".join(c for c in letters if not unicodedata.combining(c)).casefold()


def parse_numbers(page: str) -> dict[str, str]:
    """Plain rider name -> racing number, from the page with all riders."""
    numbers = {}
    for block in page.split("single-player-box")[1:]:
        block = html.unescape(block.split("</a>")[0])
        parts = [
            pattern.search(block)
            for pattern in (PLAYER_FIRST_NAME, PLAYER_SURNAME, PLAYER_NUMBER)
        ]
        if all(parts):  # some riders have no number there
            first_name, surname, number = (part[1] for part in parts)
            numbers[plain(f"{first_name} {surname}")] = number
    return numbers


def find_number(name: str, numbers: dict[str, str]) -> str:
    """Allows small differences, as the site has Parnitskyi and Partnitskyi."""
    close = difflib.get_close_matches(plain(name), numbers, n=1, cutoff=0.9)
    return numbers[close[0]] if close else ""


def assign_numbers(riders: list[Rider], numbers: dict[str, str]) -> None:
    main, reserves = riders[:MAIN_RIDERS], riders[MAIN_RIDERS:]
    for rider in main:
        rider.racing_number = find_number(rider.name, numbers)
    for rider in reserves:
        if rider.name:
            rider.racing_number = f"{rider.number}"
    # The wild card is not on the page with numbers. If more than one number is
    # missing, there is no telling which of the riders it is.
    missing = [rider for rider in main if not rider.racing_number]
    taken = {rider.racing_number for rider in main}
    if len(missing) == 1 and WILD_CARD_NUMBER not in taken:
        missing[0].racing_number = WILD_CARD_NUMBER


def season_url(players_page: str, players_url: str, season: str) -> str | None:
    link = SEASON_LINK.format(players_url=re.escape(players_url), season=season)
    found = re.search(link, players_page)
    return found[1] if found else None


class SecScraper(LineupScraper):
    site = "speedwayeuro.com"
    riders_only = True
    hosts = ("speedwayeuro.com", "pl.speedwayeuro.com")
    # The Polish page is more complete than the English one.
    players_url = "https://pl.speedwayeuro.com/players"

    def accepts(self, url: str) -> bool:
        host, path = split_url(url)
        return host in self.hosts and bool(POST_PATH.match(path))

    def fetch(self, url: str, competition: Competition) -> IndividualMatch:
        host, path = split_url(url)
        page = download(f"https://{host}{path}").decode("utf-8")
        match = self.parse(page, competition)
        try:
            numbers = self._fetch_numbers(page)
        except AppError:
            numbers = {}  # the list is still useful without them
        assign_numbers(match.entrants, numbers)
        return match

    def _fetch_numbers(self, post: str) -> dict[str, str]:
        """Numbers from the season in which the post was published."""
        players = download(self.players_url).decode("utf-8")
        published = PUBLISHED.search(post)
        url = season_url(players, self.players_url, published[1]) if published else None
        if url:
            players = download(url).decode("utf-8")
        return parse_numbers(players)

    def parse(self, page: str, competition: Competition) -> IndividualMatch:
        listed: list[tuple[str, str]] = []
        for line in page_lines(page):
            found = RIDER_LINE.match(line)
            if found and int(found[1]) == len(listed) + 1:
                listed.append((found[2], found[3] or ""))
        if len(listed) < MAIN_RIDERS:
            raise AppError("error_no_start_list")

        countries = json.loads((DATA_DIR / "countries.json").read_text(encoding="utf-8"))
        match = competition.empty_match()
        for rider, (name, country) in zip(match.entrants, listed):
            rider.name = name
            rider.country = countries.get(country.strip(), country.strip())
        return match
