"""Match data, independent of where it came from and how it is displayed."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class Rider:
    number: int
    name: str = ""


@dataclass
class Team:
    name: str = ""
    coach: str = ""
    riders: list[Rider] = field(default_factory=list)
    logo: Path | None = None

    @classmethod
    def empty(cls, numbers: list[int]) -> "Team":
        return cls(riders=[Rider(number) for number in numbers])


@dataclass
class Match(ABC):
    """What every meeting has, whether for teams or individuals."""

    date: datetime | None = None  # local time at the stadium
    stadium: str = ""
    round: str = ""

    @property
    @abstractmethod
    def riders(self) -> list[Rider]:
        """Everyone in the meeting."""


@dataclass
class TeamMatch(Match):
    home: Team = field(default_factory=Team)
    away: Team = field(default_factory=Team)

    @property
    def riders(self) -> list[Rider]:
        return self.home.riders + self.away.riders
