"""Shows a match as text, until there is a race card generator."""
from .i18n import Translator
from .models import TeamMatch

DATE_FORMAT = "%d.%m.%Y %H:%M"


def format_match(match: TeamMatch, competition_name: str, t: Translator) -> str:
    date = match.date.strftime(DATE_FORMAT) if match.date else "-"
    lines = [
        "=" * 60,
        competition_name,
        f"{t('round')}: {match.round or '-'}",
        f"{t('date')}: {date}",
        f"{t('stadium')}: {match.stadium or '-'}",
    ]
    for side, team in (("home", match.home), ("away", match.away)):
        lines += ["", f"{t(side)}: {team.name or '-'}"]
        lines += [f"{rider.number:>3}. {rider.name or '-'}" for rider in team.riders]
        lines += [f"{t('coach')}: {team.coach or '-'}", f"{t('logo')}: {team.logo or '-'}"]
    return "\n".join(lines)
