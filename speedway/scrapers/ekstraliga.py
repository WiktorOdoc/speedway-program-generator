"""Scraper for ekstraliga.pl match pages.

The site is built with Next.js, which embeds the page's data as JSON in
`self.__next_f.push(...)` script calls. Reading that is more dependable than
picking names out of the HTML tables.
"""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from .. import LOGO_DIR
from ..competitions import Competition, TeamCompetition
from ..errors import AppError
from ..models import Team, TeamMatch
from ..timezone import central_european_time
from .base import LineupScraper, download

MATCH_PATH = re.compile(r"^/(?:en/)?se/(?:match|mecz)/(\d+)/?$")
DATA_CHUNK = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', re.DOTALL)
DATA_KEY = '"data":'
# Not the "_alt_" logos: those have white lettering, for dark backgrounds.
LOGO_URL = "https://media.speedwayekstraliga.pl/teams/{team_id}_{season}_128x128.png"


def city_of(team_name: str) -> str:
    """The site writes "SPONSOR CLUB City", so the city follows the capitals."""
    words = team_name.split()
    while any(word.isupper() for word in words):
        words.pop(0)
    return " ".join(words) or team_name


class EkstraligaScraper(LineupScraper):
    site = "ekstraliga.pl"

    def accepts(self, url: str) -> bool:
        return self._match_id(url) is not None

    def fetch(self, url: str, competition: Competition) -> TeamMatch:
        page = download(f"https://ekstraliga.pl/se/mecz/{self._match_id(url)}")
        match, logo_urls = self.parse(page.decode("utf-8"), competition)
        for team, logo_url in zip((match.home, match.away), logo_urls):
            team.logo = self._fetch_logo(city_of(team.name), logo_url)
        return match

    def parse(self, page: str, competition: Competition) -> tuple[TeamMatch, list[str]]:
        """Returns the match, and the home and away logo addresses."""
        try:
            return self._build_match(self._page_data(page), competition)
        except (LookupError, TypeError, ValueError, AttributeError) as error:
            raise AppError("error_page_format") from error

    @staticmethod
    def _match_id(url: str) -> str | None:
        url = url.strip()
        try:
            parts = urlsplit(url if "://" in url else f"https://{url}")
        except ValueError:
            return None
        if parts.hostname not in ("ekstraliga.pl", "www.ekstraliga.pl"):
            return None
        found = MATCH_PATH.match(parts.path)
        return found[1] if found else None

    @staticmethod
    def _page_data(page: str) -> dict:
        text = "".join(json.loads(chunk) for chunk in DATA_CHUNK.findall(page))
        start = text.index(DATA_KEY + '{"match":') + len(DATA_KEY)
        return json.JSONDecoder().raw_decode(text, start)[0]

    def _build_match(
        self, data: dict, competition: Competition
    ) -> tuple[TeamMatch, list[str]]:
        info = data["match"]
        code = info["match_type"]["shortname"]["pl"]
        if (
            not isinstance(competition, TeamCompetition)
            or code != competition.source_codes.get(self.site)
        ):
            raise AppError(
                "error_wrong_competition",
                found=info["match_type"]["name"]["pl"],
                expected=competition.names["pl"],
            )

        match = competition.empty_match()
        if info["datetime_schedule"]:
            match.date = central_european_time(info["datetime_schedule"] / 1000)
        if info["track"]:
            track = info["track"]
            match.stadium = ", ".join(filter(None, (track["fullname"], track["city"])))
        match.round = str(info["round"] or "")

        home, away = sorted(info["card_teams"], key=lambda team: team["no"])
        self._fill_team(match.home, home)
        self._fill_team(match.away, away)

        names = {
            entry["no"]: f"{entry['rider']['name']} {entry['rider']['surname']}"
            for entry in data["lineups"] or []
            if entry["rider"]  # empty for a number nobody has been given
        }
        for rider in match.riders:
            rider.name = names.get(rider.number, "")

        logo_urls = [
            LOGO_URL.format(team_id=team["team_id"], season=info["season"])
            for team in (home, away)
        ]
        return match, logo_urls

    @staticmethod
    def _fill_team(team: Team, source: dict) -> None:
        team.name = source["team_title"] or ""
        team.coach = source["coach"] or source["manager"] or ""

    @staticmethod
    def _fetch_logo(city: str, url: str) -> Path | None:
        """Download each team's logo once. A missing one must not block the lineup.

        Files are named after the city, as the rest of the name has sponsors in it.
        """
        file_name = re.sub(r'[<>:"/\\|?*]', "_", city)
        path = LOGO_DIR / f"{file_name}.png"
        if not path.exists():
            try:
                content = download(url)
            except AppError:
                return None
            if not content.startswith(b"\x89PNG"):
                return None
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        return path
