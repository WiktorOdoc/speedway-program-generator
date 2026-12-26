"""Competitions. Each data/competitions/<id>.json file is one match type."""
import json
import tomllib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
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

    @property
    def is_custom(self) -> bool:
        """Whether its format is picked in the app."""
        return False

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


def _refitted(empty: list[Rider], typed: list[Rider]) -> list[Rider]:
    """The empty places filled in with what was typed, by position rather than number."""
    filled = [replace(rider, number=place.number) for place, rider in zip(empty, typed)]
    return filled + empty[len(filled):]


@dataclass(frozen=True)
class TeamLayout:
    names: dict[str, str]
    home_numbers: list[int]
    away_numbers: list[int]
    heats: tuple[Heat, ...]
    optional_heat: Heat | None = None  # one that can be ticked, after the others


@dataclass(frozen=True, kw_only=True)
class CustomTeamCompetition(TeamCompetition):
    """A team match typed in by hand, in the chosen layout."""

    layouts: tuple[TeamLayout, ...]
    chosen: int = 0  # position of the layout
    with_optional: bool = False  # kept while another layout is chosen

    @property
    def is_custom(self) -> bool:
        return True

    def with_layout(self, index: int) -> "CustomTeamCompetition":
        return replace(self, chosen=index)._configured()

    def with_optional_heat(self, included: bool) -> "CustomTeamCompetition":
        return replace(self, with_optional=included)._configured()

    def _configured(self) -> "CustomTeamCompetition":
        layout = self.layouts[self.chosen]
        heats = layout.heats
        if self.with_optional and layout.optional_heat:
            heats += (layout.optional_heat,)
        return replace(
            self, heats=heats,
            home_numbers=layout.home_numbers, away_numbers=layout.away_numbers,
        )

    def refit(self, match: TeamMatch, typed: list[list[Rider]]) -> TeamMatch:
        """The match in this layout. `typed` has every rider entered, by team."""
        empty = self.empty_match()
        home, away = typed
        return replace(
            match,
            home=replace(match.home, riders=_refitted(empty.home.riders, home)),
            away=replace(match.away, riders=_refitted(empty.away.riders, away)),
        )


@dataclass(frozen=True)
class Formula:
    names: dict[str, str]
    heats: tuple[Heat, ...]  # without those after the main ones
    stage: int  # position of the stage that usually follows it


@dataclass(frozen=True)
class Stage:
    """What can be ridden between the main heats and the final."""

    names: dict[str, str]
    heats: list[dict[str, dict[str, str]]]  # name and note of each
    final_note: dict[str, str]


@dataclass(frozen=True)
class IndividualOptions:
    formula: int = 0  # position in the formulas
    stage: int = 0  # position in the stages
    final: bool = True
    run_off: bool = False
    notes: bool = True  # who qualifies, under the last heats
    reserves: int = 2
    clubs: bool = False  # instead of countries


@dataclass(frozen=True, kw_only=True)
class CustomIndividualCompetition(IndividualCompetition):
    """An individual meeting typed in by hand, in the chosen format."""

    formulas: tuple[Formula, ...]
    stages: tuple[Stage, ...]
    main_riders: int
    max_reserves: int
    helmets: tuple[str, ...]  # in the heats after the main ones
    final_names: dict[str, str]
    run_off_names: dict[str, str]
    options: IndividualOptions = field(default_factory=IndividualOptions)

    @property
    def is_custom(self) -> bool:
        return True

    def with_options(self, options: IndividualOptions) -> "CustomIndividualCompetition":
        before = self.options
        # Another formula brings its usual stage, unless another has been picked.
        if options.formula != before.formula and before.stage == self.formulas[before.formula].stage:
            options = replace(options, stage=self.formulas[options.formula].stage)
        return self._configured(options)

    def _configured(self, options: IndividualOptions) -> "CustomIndividualCompetition":
        return replace(
            self, options=options, heats=self._heats(options),
            rider_count=self.main_riders + options.reserves, shows_clubs=options.clubs,
        )

    def _heats(self, options: IndividualOptions) -> tuple[Heat, ...]:
        stage = self.stages[options.stage]
        last = [(heat["name"], heat["note"]) for heat in stage.heats]
        if options.final:
            last.append((self.final_names, stage.final_note))
        main = list(self.formulas[options.formula].heats)
        if not last:  # the total at the end of the table is enough, also with a run-off
            main[-1] = replace(main[-1], total_after=False)
        entries = tuple(HeatEntry(helmet) for helmet in self.helmets)
        run_off = Heat(None, entries, nominated=True, names=self.run_off_names)
        return tuple(main) + ((run_off,) if options.run_off else ()) + tuple(
            Heat(number, entries, nominated=True, names=names, notes=note if options.notes else {})
            for number, (names, note) in enumerate(last, start=len(main) + 1)
        )

    def refit(self, match: IndividualMatch, typed: list[list[Rider]]) -> IndividualMatch:
        """The match in this format. `typed` has every rider entered, in one list."""
        entrants = _refitted(self.empty_match().entrants, typed[0])
        return replace(match, entrants=entrants, shows_clubs=self.shows_clubs)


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
        "sources": {site: Source(**source) for site, source in data.get("sources", {}).items()},
        "is_default": data.get("default", False),
    }
    if data["kind"] == "custom_team":
        return _load_custom_team(data, common)
    if data["kind"] == "custom_individual":
        return _load_custom_individual(data, common)
    common["heats"] = load_race_order(data["race_order"])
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


def _load_layout(data: dict) -> TeamLayout:
    heats = load_race_order(data["race_order"])
    optional = None
    if extra := data.get("optional_heat"):
        entries = tuple(HeatEntry(helmet) for helmet in extra["helmets"])
        optional = Heat(len(heats) + 1, entries, nominated=True, names=extra["name"])
    return TeamLayout(data["name"], data["home_numbers"], data["away_numbers"], heats, optional)


def _load_custom_team(data: dict, common: dict) -> CustomTeamCompetition:
    layouts = tuple(_load_layout(layout) for layout in data["layouts"])
    first = layouts[0]
    return CustomTeamCompetition(
        **common, heats=first.heats, layouts=layouts,
        home_numbers=first.home_numbers, away_numbers=first.away_numbers,
    )


def _load_custom_individual(data: dict, common: dict) -> CustomIndividualCompetition:
    formulas = tuple(
        Formula(
            formula["name"],
            tuple(heat for heat in load_race_order(formula["race_order"]) if not heat.nominated),
            formula["stage"],
        )
        for formula in data["formulas"]
    )
    competition = CustomIndividualCompetition(
        **common, heats=(), rider_count=data["riders"],
        formulas=formulas,
        stages=tuple(
            Stage(stage["name"], stage["heats"], stage["final_note"]) for stage in data["stages"]
        ),
        main_riders=data["riders"],
        max_reserves=data["max_reserves"],
        helmets=tuple(data["helmets"]),
        final_names=data["final"],
        run_off_names=data["run_off"],
    )
    return competition._configured(
        IndividualOptions(stage=formulas[0].stage, reserves=data["max_reserves"])
    )


def load_competitions() -> list[Competition]:
    """All competitions: team ones first. Of each kind the default is first, the custom last."""
    found = [_load(path) for path in sorted((DATA_DIR / "competitions").glob("*.json"))]
    return sorted(
        found,
        key=lambda c: (not isinstance(c, TeamCompetition), c.is_custom, not c.is_default),
    )
