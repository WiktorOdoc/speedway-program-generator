"""Competitions. Each data/competitions/<id>.json file is one match type."""
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from . import DATA_DIR
from .models import Match, Team, TeamMatch


@dataclass(frozen=True)
class Competition(ABC):
    id: str
    names: dict[str, str]  # language code -> name
    source_codes: dict[str, str]  # site -> that site's code for this competition
    is_default: bool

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


def _load(path: Path) -> Competition:
    data = json.loads(path.read_text(encoding="utf-8"))
    common = {
        "id": path.stem,
        "names": data["name"],
        "source_codes": data.get("source_codes", {}),
        "is_default": data.get("default", False),
    }
    if data["kind"] == "team":
        return TeamCompetition(
            **common,
            home_numbers=data["home_numbers"],
            away_numbers=data["away_numbers"],
        )
    raise ValueError(f"{path.name}: unknown kind {data['kind']!r}")


def load_competitions() -> list[Competition]:
    """All competitions, the default one first."""
    found = [_load(path) for path in sorted((DATA_DIR / "competitions").glob("*.json"))]
    return sorted(found, key=lambda competition: not competition.is_default)
