"""Scraper for Speedway Grand Prix events on fimspeedway.com.

The page's data is in a JSON script called __NEXT_DATA__. Its `drawEntries` are
the riders in the order of the draw, which decides who rides in which heat.
"""
import json
import re
from datetime import datetime

from ..competitions import Competition, IndividualCompetition
from ..errors import AppError
from ..meetings import Meeting
from ..models import IndividualMatch
from .base import LineupScraper, download, split_url

EVENT_PATH = re.compile(r"^/(?:rounds|results)/([\w-]+)/?$")
PAGE_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL)
CALENDAR_URL = "https://fimspeedway.com/sgp/calendar"


class FimScraper(LineupScraper):
    site = "fimspeedway.com"

    def accepts(self, url: str) -> bool:
        return self._event(url) is not None

    def fetch(self, url: str, competition: Competition) -> IndividualMatch:
        page = download(f"https://fimspeedway.com/rounds/{self._event(url)}")
        return self.parse(page.decode("utf-8"), competition)

    def calendar(self) -> list[Meeting]:
        """The season's Grand Prix rounds. `ready` is not known from this page."""
        return self.parse_calendar(download(CALENDAR_URL).decode("utf-8"))

    def parse_calendar(self, page: str) -> list[Meeting]:
        try:
            data = json.loads(PAGE_DATA.search(page)[1])
            meetings = []
            for info in data["props"]["pageProps"]["initialRounds"]:
                if not info["startsAt"]:
                    continue
                when = datetime.fromisoformat(info["startsAt"])
                meetings.append(Meeting(
                    day=when.date(),
                    start=when.time() if when.hour or when.minute else None,
                    names=(info["title"],),
                    round=str(info["seasonOffset"] or ""),
                    url=f"https://fimspeedway.com/rounds/{info['slug']}",
                    ready=False,
                ))
            return meetings
        except (LookupError, TypeError, ValueError, AttributeError) as error:
            raise AppError("error_page_format") from error

    def has_riders(self, url: str) -> bool:
        """Whether the draw for a round is out."""
        try:
            data = json.loads(PAGE_DATA.search(download(url).decode("utf-8"))[1])
            entries = data["props"]["pageProps"]["round"]["drawEntries"] or []
            return any(entry["entry"]["object"] for entry in entries)
        except (AppError, LookupError, TypeError, ValueError, AttributeError):
            return False  # the calendar is still worth showing

    def parse(self, page: str, competition: Competition) -> IndividualMatch:
        try:
            data = json.loads(PAGE_DATA.search(page)[1])
            return self._build_match(data["props"]["pageProps"]["round"], competition)
        except (LookupError, TypeError, ValueError, AttributeError) as error:
            raise AppError("error_page_format") from error

    def _event(self, url: str) -> str | None:
        host, path = split_url(url)
        found = EVENT_PATH.match(path) if host == self.site else None
        return found[1] if found else None

    def _build_match(self, info: dict, competition: Competition) -> IndividualMatch:
        championships = {item["slug"]: item["title"] for item in info["championships"]}
        if (
            not isinstance(competition, IndividualCompetition)
            or not championships.keys() & set(competition.sources[self.site].codes)
        ):
            raise AppError(
                "error_wrong_competition",
                found=", ".join(championships.values()),
                expected=competition.names["pl"],
            )

        match = competition.empty_match()
        match.name = info["title"] or ""
        match.round = str(info["seasonOffset"] or "")
        if info["startsAt"]:  # already in the stadium's local time
            match.date = datetime.fromisoformat(info["startsAt"])
        if info["venue"]:
            # "Torun - Motoarena Toruń": the city, then the stadium
            match.stadium = info["venue"]["title"].split(" - ", 1)[-1]

        # Empty until the riders have chosen their numbers.
        for rider, draw_entry in zip(match.entrants, info["drawEntries"] or []):
            entry = draw_entry["entry"]
            person = entry["object"]
            if person:
                rider.name = f"{person['firstName']} {person['lastName']}"
                rider.country = (person["country"] or {}).get("cio_code") or ""
                rider.racing_number = entry["number"] or ""
        return match
