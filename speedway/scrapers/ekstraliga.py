"""Scraper for ekstraliga.pl match pages.

The site is built with Next.js, which embeds the page's data as JSON in
`self.__next_f.push(...)` script calls. Reading that is more dependable than
picking names out of the HTML tables.
"""
import json
import re
from dataclasses import replace
from pathlib import Path

from .. import LOGO_DIR
from ..competitions import Competition, TeamCompetition
from ..errors import AppError
from ..meetings import Meeting
from ..models import Team, TeamMatch
from ..timezone import central_european_time
from .base import LineupScraper, download, split_url

# "2se" is the 2. Ekstraliga's side of the site. Both have the matches of both.
MATCH_PATH = re.compile(r"^/(?:en/)?2?se/(?:match|mecz)/(\d+)/?$")
DATA_CHUNK = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', re.DOTALL)
DATA_KEY = '"data":'
CALENDAR_URL = "https://ekstraliga.pl/se/terminarz-i-wyniki/{code}/{year}"
CALENDAR_EVENT = re.compile(r'"event":(?=\{"id")')
# A match that has no page yet links to the site's phone app instead.
CALENDAR_LINK = re.compile(r'href="/se/mecz/(\d+)"')
# Not the "_alt_" logos: those have white lettering, for dark backgrounds.
# Leagues below the top one add their number to the season.
LOGO_URL = "https://media.speedwayekstraliga.pl/teams/{team_id}_{season}{league}_128x128.png"


def city_of(team_name: str) -> str:
    """The site writes "SPONSOR CLUB City", so the city follows the capitals."""
    words = team_name.split()
    while any(word.isupper() for word in words):
        words.pop(0)
    return " ".join(words) or team_name


def _logo_urls(team_id, season, match_type_id) -> list[str]:
    """Where a team's logo may be: with the league's number, or without."""
    return [
        LOGO_URL.format(team_id=team_id, season=season, league=league)
        for league in (f"_{match_type_id}", "")
    ]


class EkstraligaScraper(LineupScraper):
    site = "ekstraliga.pl"

    def accepts(self, url: str) -> bool:
        return self._match_id(url) is not None

    def fetch(self, url: str, competition: Competition) -> TeamMatch:
        page = download(f"https://ekstraliga.pl/se/mecz/{self._match_id(url)}")
        match, logo_urls = self.parse(page.decode("utf-8"), competition)
        for team, urls in zip((match.home, match.away), logo_urls):
            team.logo = self._fetch_logo(city_of(team.name), urls)
        return match

    def calendar(self, code: str, year: int) -> list[Meeting]:
        """A league's matches in a season. Empty if there is no calendar yet."""
        url = CALENDAR_URL.format(code=code, year=year)
        try:
            page = download(url)
        except AppError as error:
            if getattr(error.__cause__, "code", None) == 404:
                return []
            raise
        return self.parse_calendar(page.decode("utf-8"))

    def with_logos(self, meetings: list[Meeting]) -> list[Meeting]:
        """The same meetings with the teams' logos, downloading any not held yet."""
        return [
            replace(meeting, logos=tuple(
                self._fetch_logo(city_of(name), list(urls))
                for name, urls in zip(meeting.names, meeting.logo_urls)
            ))
            for meeting in meetings
        ]

    def parse_calendar(self, page: str) -> list[Meeting]:
        try:
            text = "".join(json.loads(chunk) for chunk in DATA_CHUNK.findall(page))
            events = [
                json.JSONDecoder().raw_decode(text, found.end())[0]
                for found in CALENDAR_EVENT.finditer(text)
            ]
            if not events:
                raise ValueError("no matches in the calendar")
            linked = set(CALENDAR_LINK.findall(page))
            return [
                self._meeting(event, str(event["id"]) in linked)
                for event in events
                if event["datetime_schedule"]
            ]
        except (LookupError, TypeError, ValueError, AttributeError) as error:
            raise AppError("error_page_format") from error

    @staticmethod
    def _meeting(event: dict, linked: bool) -> Meeting:
        when = central_european_time(event["datetime_schedule"] / 1000)
        name = (event["name"] or {}).get("pl") or "?"
        return Meeting(
            day=when.date(),
            # Midnight stands for a time that has not been set.
            start=when.time() if when.hour or when.minute else None,
            names=tuple(name.split(" - ")),
            round=str(event["round"] or ""),
            url=f"https://ekstraliga.pl/se/mecz/{event['id']}",
            ready=linked,
            logo_urls=tuple(
                tuple(_logo_urls(team["team_id"], event.get("season"), event.get("match_type_id")))
                for team in sorted(event.get("card_teams") or [], key=lambda team: team["no"])
            ),
        )

    def parse(
        self, page: str, competition: Competition
    ) -> tuple[TeamMatch, list[list[str]]]:
        """Returns the match, and the addresses to try for the home and away logos."""
        try:
            return self._build_match(self._page_data(page), competition)
        except (LookupError, TypeError, ValueError, AttributeError) as error:
            raise AppError("error_page_format") from error

    def _match_id(self, url: str) -> str | None:
        host, path = split_url(url)
        found = MATCH_PATH.match(path) if host == self.site else None
        return found[1] if found else None

    @staticmethod
    def _page_data(page: str) -> dict:
        text = "".join(json.loads(chunk) for chunk in DATA_CHUNK.findall(page))
        start = text.index(DATA_KEY + '{"match":') + len(DATA_KEY)
        return json.JSONDecoder().raw_decode(text, start)[0]

    def _build_match(
        self, data: dict, competition: Competition
    ) -> tuple[TeamMatch, list[list[str]]]:
        info = data["match"]
        code = info["match_type"]["shortname"]["pl"]
        if (
            not isinstance(competition, TeamCompetition)
            or code not in competition.sources[self.site].codes
        ):
            raise AppError(
                "error_wrong_competition",
                found=info["match_type"]["name"]["pl"],
                expected=competition.names["pl"],
            )

        match = competition.empty_match()
        match.league = competition.sources[self.site].codes[code]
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
            _logo_urls(team["team_id"], info["season"], info["match_type_id"])
            for team in (home, away)
        ]
        return match, logo_urls

    @staticmethod
    def _fill_team(team: Team, source: dict) -> None:
        team.name = source["team_title"] or ""
        team.coach = source["coach"] or ""
        team.manager = source["manager"] or ""

    @staticmethod
    def _fetch_logo(city: str, urls: list[str]) -> Path | None:
        """Download each team's logo once. A missing one must not block the lineup.

        Files are named after the city, as the rest of the name has sponsors in it.
        """
        file_name = re.sub(r'[<>:"/\\|?*]', "_", city)
        path = LOGO_DIR / f"{file_name}.png"
        if path.exists():
            return path
        for url in urls:
            try:
                content = download(url)
            except AppError:
                continue
            if content.startswith(b"\x89PNG"):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
                return path
        return None
