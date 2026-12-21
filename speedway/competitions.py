"""Competitions. Each data/competitions/<id>.json file is one match type."""
import json
import tomllib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from . import DATA_DIR, today
from .models import Heat, HeatEntry, IndividualMatch, Match, Rider, Team, TeamMatch


@dataclass(frozen=True)
class Source:
    """How one website covers a competition."""

    # Text of a link -> language code -> page that lists the meetings.
    meetings: dict[str, dict[str, str]]
    # The site's own codes for the competitions -> their names.
    codes: dict[str, str] = field(default_factory=dict)

    def meetings_links(self, language: str) -> list[tuple[str, str]]:
        """Text and address of each link."""
        year = today().year
        return [
            (text, urls[language].format(year=year)) for text, urls in self.meetings.items()
        ]


@dataclass(frozen=True)
class Competition(ABC):
    id: str
    names: dict[str, str]  # language code -> name
    sources: dict[str, Source]  # by site
    is_default: bool
    heats: tuple[Heat, ...]

    @abstractmethod
    def empty_match(self) -> Match:
        """A match with the right rider numbers and no names."""


@dataclass(frozen=True)
class TeamCompetition(Competition):
    home_numbers: list[int]
    away_numbers: list[int]

    def empty_match(self) -> TeamMatch:
        return TeamMatch(
            home=Team.empty(self.home_numbers), away=Team.empty(self.away_numbers)
        )


@dataclass(frozen=True)
class IndividualCompetition(Competition):
    rider_count: int  # including reserves
    shows_clubs: bool = False  # instead of countries

    @property
    def reserves(self) -> set[int]:
        """Rider numbers that no heat in the race order includes."""
        riding = {entry.number for heat in self.heats for entry in heat.entries}
        return set(range(1, self.rider_count + 1)) - riding

    def empty_match(self) -> IndividualMatch:
        numbers = range(1, self.rider_count + 1)
        return IndividualMatch(
            entrants=[Rider(number) for number in numbers], shows_clubs=self.shows_clubs,
            logo=competition_logo(self.id),
        )


def competition_logo(competition_id: str) -> Path | None:
    """data/logos/<id>.png. A <id>.local.png beside it, which Git ignores, comes first."""
    for name in (f"{competition_id}.local.png", f"{competition_id}.png"):
        path = DATA_DIR / "logos" / name
        if path.exists():
            return path
    return None


def load_race_order(name: str) -> tuple[Heat, ...]:
    """Read data/race_orders/<name>.toml. Heats are numbered in file order."""
    path = DATA_DIR / "race_orders" / f"{name}.toml"
    data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    totals_after = data.get("totals_after", [])
    heats = [
        Heat(
            number,
            tuple(HeatEntry(helmet, rider) for rider, helmet in entries),
            total_after=number in totals_after,
        )
        for number, entries in enumerate(data["heats"], start=1)
    ]
    heats += [
        Heat(number, tuple(HeatEntry(helmet) for helmet in helmets), nominated=True)
        for number, helmets in enumerate(
            data.get("nominated_heats", []), start=len(heats) + 1
        )
    ]
    heats += [
        Heat(
            number,
            tuple(HeatEntry(helmet) for helmet in final["helmets"]),
            nominated=True,
            names=final["name"],
            notes=final["note"],
        )
        for number, final in enumerate(data.get("finals", []), start=len(heats) + 1)
    ]
    return tuple(heats)


def _load(path: Path) -> Competition:
    data = json.loads(path.read_text(encoding="utf-8"))
    common = {
        "id": path.stem,
        "names": data["name"],
        "sources": {site: Source(**source) for site, source in data["sources"].items()},
        "is_default": data.get("default", False),
        "heats": load_race_order(data["race_order"]),
    }
    if data["kind"] == "team":
        return TeamCompetition(
            **common,
            home_numbers=data["home_numbers"],
            away_numbers=data["away_numbers"],
        )
    if data["kind"] == "individual":
        return IndividualCompetition(
            **common,
            rider_count=data["riders"],
            shows_clubs=data.get("shows_clubs", False),
        )
    raise ValueError(f"{path.name}: unknown kind {data['kind']!r}")


def load_competitions() -> list[Competition]:
    """All competitions: team ones first, and the default first of its kind."""
    found = [_load(path) for path in sorted((DATA_DIR / "competitions").glob("*.json"))]
    return sorted(
        found, key=lambda c: (not isinstance(c, TeamCompetition), not c.is_default)
    )
