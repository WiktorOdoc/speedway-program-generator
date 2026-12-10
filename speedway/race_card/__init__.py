"""Printable race cards. A new kind of match needs its own card in CARDS."""
import re

from ..i18n import Translator
from ..models import Heat, IndividualMatch, Match, TeamMatch
from .base import RaceCard, Theme
from .individual import IndividualRaceCard
from .team import TeamRaceCard

CARDS: dict[type[Match], type[RaceCard]] = {
    TeamMatch: TeamRaceCard,
    IndividualMatch: IndividualRaceCard,
}


def create_race_card(match: Match, heats: tuple[Heat, ...], t: Translator) -> bytes:
    """The race card as the contents of a PDF file."""
    return CARDS[type(match)](match, heats, t, Theme.load()).render()


def suggested_file_name(match: Match) -> str:
    date = match.date.strftime("%Y-%m-%d") if match.date else ""
    name = " ".join(filter(None, (date, match.title))) or "speedway"
    return re.sub(r'[<>:"/\\|?*]', "_", name) + ".pdf"
