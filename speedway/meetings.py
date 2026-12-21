"""A meeting as listed in a site's calendar, before its lineup is loaded."""
from dataclasses import dataclass
from datetime import date, time
from pathlib import Path


@dataclass(frozen=True)
class Meeting:
    day: date
    start: time | None  # None while the calendar does not say
    names: tuple[str, ...]  # the home and away teams, or the name of the event
    round: str
    url: str
    ready: bool  # whether the riders can be loaded
    logo_urls: tuple[tuple[str, ...], ...] = ()  # addresses to try for each team
    logos: tuple[Path | None, ...] = ()  # downloaded for the listed meetings only
