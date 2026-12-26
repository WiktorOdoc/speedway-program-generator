"""Match data, independent of where it came from and how it is displayed."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class Rider:
    number: int  # place in the line-up, which decides the heats
    name: str = ""
    racing_number: str = ""  # the rider's own number, in individual meetings
    country: str = ""  # three-letter code, of the club in some competitions


@dataclass(frozen=True)
class HeatEntry:
    helmet: str  # a helmet colour from data/theme.toml
    number: int | None = None  # None until a rider is nominated


@dataclass(frozen=True)
class Heat:
    number: int | None  # None for a run-off: it is not counted and has no column
    entries: tuple[HeatEntry, ...]
    nominated: bool = False  # riders are chosen during the match
    total_after: bool = False  # a running total is written down after it
    names: dict[str, str] = field(default_factory=dict)  # language code -> name
    notes: dict[str, str] = field(default_factory=dict)  # who rides in it


@dataclass
class Team:
    name: str = ""
    coach: str = ""
    manager: str = ""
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
    def has_time(self) -> bool:
        """Midnight stands for a time that has not been set."""
        return bool(self.date and (self.date.hour or self.date.minute))

    @property
    @abstractmethod
    def title(self) -> str:
        """Short name of the meeting, e.g. for the file name."""

    @property
    @abstractmethod
    def riders(self) -> list[Rider]:
        """Everyone in the meeting."""

    @property
    def rider_groups(self) -> list[list[Rider]]:
        """The riders, by team if there are teams."""
        return [self.riders]


@dataclass
class TeamMatch(Match):
    league: str = ""
    home: Team = field(default_factory=Team)
    away: Team = field(default_factory=Team)

    @property
    def title(self) -> str:
        return " - ".join(filter(None, (self.home.name, self.away.name)))

    @property
    def riders(self) -> list[Rider]:
        return self.home.riders + self.away.riders

    @property
    def rider_groups(self) -> list[list[Rider]]:
        return [self.home.riders, self.away.riders]


@dataclass
class IndividualMatch(Match):
    name: str = ""
    entrants: list[Rider] = field(default_factory=list)
    shows_clubs: bool = False  # whether `country` holds clubs
    logo: Path | None = None  # the competition's

    @property
    def title(self) -> str:
        return self.name

    @property
    def riders(self) -> list[Rider]:
        return self.entrants
