"""Which meetings are coming up, from the calendars of the sites.

Race weeks run to Tuesday, as matches are ridden from Friday to Sunday and
postponed ones often on the following Monday or Tuesday.
"""
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, time, timedelta

from . import today
from .errors import AppError
from .meetings import Meeting
from .scrapers.ekstraliga import EkstraligaScraper
from .scrapers.fim import FimScraper

TUESDAY = 1  # as counted by date.weekday()


@dataclass(frozen=True)
class Section:
    competition_id: str  # the match type that loads its meetings
    title: str
    load: Callable[[], list[Meeting]]  # downloads; raises AppError


def week_end(day: date) -> date:
    """The last day listed when looking from `day`.

    That is the coming Tuesday. On Monday and Tuesday it is the one a week
    later, so that the weekend ahead is included.
    """
    end = day + timedelta(days=(TUESDAY - day.weekday()) % 7)
    if day.weekday() <= TUESDAY:
        end = day + timedelta(days=TUESDAY - day.weekday() + 7)
    return end


def this_week(meetings: list[Meeting], day: date) -> list[Meeting]:
    """Meetings from `day` to the end of its week.

    If there are none, those of the first later week that has any.
    """
    ahead = sorted(
        (meeting for meeting in meetings if meeting.day >= day),
        key=lambda meeting: (meeting.day, meeting.start or time()),
    )
    if not ahead:
        return []
    end = week_end(day)
    if ahead[0].day > end:
        end = week_end(ahead[0].day)
    return [meeting for meeting in ahead if meeting.day <= end]


def next_event(meetings: list[Meeting], day: date) -> list[Meeting]:
    """The nearest meeting, and any other on the same weekend."""
    ahead = sorted(
        (meeting for meeting in meetings if meeting.day >= day), key=lambda meeting: meeting.day
    )
    return [meeting for meeting in ahead if meeting.day - ahead[0].day <= timedelta(days=2)]


def _league(code: str) -> list[Meeting]:
    scraper = EkstraligaScraper()
    now = today()
    season = scraper.calendar(code, now.year)
    found = this_week(season, now)
    if not found:
        # At the end of a season the next meetings are in next year's calendar.
        try:
            found = this_week(scraper.calendar(code, now.year + 1), now)
        except AppError as error:
            # This season's page was understood, so the site has not changed:
            # next year's just has no matches yet.
            if not season or error.key != "error_page_format":
                raise
    return scraper.with_logos(found)


def _grand_prix() -> list[Meeting]:
    scraper = FimScraper()
    # Its calendar always shows the season that is coming or under way.
    found = next_event(scraper.calendar(), today())
    return [replace(meeting, ready=scraper.has_riders(meeting.url)) for meeting in found]


SECTIONS = (
    Section("ekstraliga", "PGE Ekstraliga", lambda: _league("pgee")),
    Section("ekstraliga", "Metalkas 2. Ekstraliga", lambda: _league("m2e")),
    Section("sgp", "Speedway Grand Prix", _grand_prix),
)
