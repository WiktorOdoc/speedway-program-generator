import tkinter as tk
import webbrowser
from concurrent.futures import Future, ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk

from PIL import Image, ImageTk  # Pillow is installed along with ReportLab

from . import DATA_DIR, style
from .competitions import Competition, IndividualCompetition, TeamCompetition, load_competitions
from .custom_options import OPTION_BARS
from .dropdown import Dropdown
from .errors import AppError
from .i18n import Translator
from .meetings import Meeting
from .models import IndividualMatch, Match, Rider, Team, TeamMatch
from .name_swaps import apply_name_swaps
from .preview import Content, PreviewWindow
from .race_card import create_race_card, suggested_file_name
from .scrapers import LineupScraper, scraper_for, scrapers_for
from .taskbar import set_taskbar_identity
from .upcoming import SECTIONS, Section
from .upcoming_view import UpcomingView

ICON = DATA_DIR / "logos" / "icon.ico"
LOGO_SIZE = 64  # team logos
HEADER_ICON_SIZE = 48
DATE_FORMAT = "%d.%m.%Y %H:%M"
DAY_FORMAT = "%d.%m.%Y"  # while the time is not known


def parse_date(text: str) -> datetime | None:
    """Raises ValueError if it is not a date in one of the two formats."""
    form = DATE_FORMAT if " " in text else DAY_FORMAT
    return datetime.strptime(text, form) if text else None


def add_field(
    parent, row: int, label: str, value: str,
    *, column: int = 0, span: int = 1, width: int = 36,
) -> tk.StringVar:
    """Add a text box with its label to the left and return its variable."""
    variable = tk.StringVar(parent, value)
    ttk.Label(parent, text=label, style="Field.TLabel").grid(
        row=row, column=column, sticky="e", padx=(8 if column else 0, 8)
    )
    ttk.Entry(parent, textvariable=variable, width=width).grid(
        row=row, column=column + 1, columnspan=span, sticky="ew", pady=1
    )
    return variable


def add_stacked_field(
    parent, row: int, column: int, label: str, value: str, width: int
) -> tk.StringVar:
    """Add a text box with its label above and return its variable."""
    variable = tk.StringVar(parent, value)
    place = {"column": column, "sticky": "ew", "padx": 4}
    ttk.Label(parent, text=label, style="Field.TLabel").grid(row=row, **place)
    ttk.Entry(parent, textvariable=variable, width=width).grid(row=row + 1, **place)
    return variable


def number_badge(parent, number: int) -> ttk.Label:
    return ttk.Label(parent, text=str(number), width=3, anchor="center", style="Number.TLabel")


class TeamEditor(ttk.Frame):
    """Editable name, riders and coach of one team."""

    def __init__(
        self, parent, title: str, team: Team, t: Translator,
        color: str, helmets: tuple[str, str],
    ):
        super().__init__(parent, style="Card.TFrame", padding=1)
        self.team = team
        self.t = t
        self._add_heading(title, color, helmets)
        body = ttk.Frame(self, padding=(12, 6, 12, 10))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        self._add_top(body)
        self.riders = []
        for row, rider in enumerate(team.riders, start=1):
            variable = tk.StringVar(body)
            number_badge(body, rider.number).grid(row=row, column=0, sticky="e", padx=(0, 8))
            ttk.Entry(body, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=1)
            self.riders.append(variable)
        self.show(team)

    def show(self, team: Team) -> None:
        """Put a team's data in the boxes. It must have the same rider numbers."""
        self.team = team
        self.name.set(team.name)
        self.coach.set(team.coach)
        self.manager.set(team.manager)
        for variable, rider in zip(self.riders, team.riders):
            variable.set(rider.name)
        self._show_logo()

    def _add_top(self, parent) -> None:
        """The logo, with the team's name, coach and manager beside it."""
        t = self.t
        top = ttk.Frame(parent)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        top.columnconfigure(1, weight=1)
        self._add_logo(top)
        fields = ttk.Frame(top)
        fields.grid(row=0, column=1, sticky="ew")
        fields.columnconfigure((1, 3), weight=1)
        self.name = add_field(fields, 0, t("team_name"), "", span=3)
        # Side by side, so that the window does not get taller.
        self.coach = add_field(fields, 1, t("coach"), "", width=19)
        self.manager = add_field(fields, 1, t("manager"), "", column=2, width=19)

    def _add_heading(self, title: str, color: str, helmets: tuple[str, str]) -> None:
        heading = tk.Frame(self, background=color)
        heading.pack(fill="x")
        tk.Label(
            heading, text=title.upper(), background=color, foreground=style.WHITE,
            font=style.HEADING, padx=12, pady=4,
        ).pack(side="left")
        # The helmet colours this team rides in.
        for helmet in reversed(helmets):
            tk.Frame(
                heading, background=helmet, width=16, height=16,
                highlightthickness=1, highlightbackground=style.WHITE,
            ).pack(side="right", padx=(0, 8))

    def _add_logo(self, parent) -> None:
        # The space is kept without a logo too, so the window does not jump.
        area = ttk.Frame(parent, width=LOGO_SIZE, height=LOGO_SIZE)
        area.grid(row=0, column=0, padx=(0, 10))
        area.pack_propagate(False)
        self.logo = ttk.Label(area)
        self.logo.pack(expand=True)

    def _show_logo(self) -> None:
        logo = style.team_logo(self.team.logo, LOGO_SIZE)
        # Kept on self: Tk drops images that Python no longer refers to.
        self._image = ImageTk.PhotoImage(logo, master=self)
        self.logo.configure(image=self._image)

    def save(self) -> None:
        self.team.name = self.name.get().strip()
        self.team.coach = self.coach.get().strip()
        self.team.manager = self.manager.get().strip()
        for rider, variable in zip(self.team.riders, self.riders):
            rider.name = variable.get().strip()


class MatchEditor(ttk.Frame):
    """Edits what every match has. Subclasses add the riders."""

    def __init__(
        self, parent, match: Match, competition: Competition,
        t: Translator, date_text: str | None,
    ):
        super().__init__(parent, style="Page.TFrame")
        self.match = match
        if date_text is None:
            form = DATE_FORMAT if match.has_time else DAY_FORMAT
            date_text = match.date.strftime(form) if match.date else ""
        # Column 0 is left for what a subclass adds before these.
        self.details = ttk.Frame(self, style="Card.TFrame", padding=(10, 6, 10, 8))
        self.details.pack(fill="x", pady=(0, 8))
        self.details.columnconfigure(2, weight=1)
        self.date = add_stacked_field(
            self.details, 0, 1, f"{t('date')} ({t('date_hint')})", date_text, width=18
        )
        self.stadium = add_stacked_field(self.details, 0, 2, t("stadium"), match.stadium, width=30)
        self.round = add_stacked_field(self.details, 0, 3, t("round"), match.round, width=8)

    def show(self, match: Match, date_text: str | None = None) -> None:
        """Put another match of the same type in the boxes, without rebuilding them."""
        self.match = match
        if date_text is None:
            form = DATE_FORMAT if match.has_time else DAY_FORMAT
            date_text = match.date.strftime(form) if match.date else ""
        self.date.set(date_text)
        self.stadium.set(match.stadium)
        self.round.set(match.round)

    def save_texts(self) -> None:
        """Save everything except the date, which may be half-typed."""
        self.match.stadium = self.stadium.get().strip()
        self.match.round = self.round.get().strip()

    def save(self) -> None:
        text = self.date.get().strip()
        try:
            date = parse_date(text)
        except ValueError:
            raise AppError("error_bad_date", value=text) from None
        self.save_texts()
        self.match.date = date

    def draft(self) -> tuple[Match, bool]:
        """A copy as typed so far, and whether the date is valid.

        While the time is being typed, the day alone is used.
        """
        self.save_texts()
        text = self.date.get().strip()
        valid, date = True, None
        try:
            date = parse_date(text)
        except ValueError:
            valid = False
            try:
                date = parse_date(text.split()[0])
            except ValueError:
                pass  # not even the day is complete
        return replace(deepcopy(self.match), date=date), valid


class TeamMatchEditor(MatchEditor):
    match: TeamMatch

    def __init__(
        self, parent, match: TeamMatch, competition: Competition,
        t: Translator, date_text: str | None,
    ):
        super().__init__(parent, match, competition, t, date_text)
        # A custom match need not be in a league, e.g. a sparring.
        label = t("custom_league" if competition.is_custom else "league")
        self.league = add_stacked_field(self.details, 0, 0, label, match.league, width=22)
        teams = ttk.Frame(self, style="Page.TFrame")
        teams.pack(fill="both", expand=True)
        teams.columnconfigure((0, 1), weight=1, uniform="team")
        self.teams = [
            TeamEditor(
                teams, t("home"), match.home, t, style.BLUE, (style.RED, style.HELMET_BLUE)
            ),
            TeamEditor(
                teams, t("away"), match.away, t, style.BLACK, (style.HELMET_WHITE, style.YELLOW)
            ),
        ]
        for column, editor in enumerate(self.teams):
            editor.grid(row=0, column=column, sticky="nsew", padx=(10 * column, 0))

    def show(self, match: TeamMatch, date_text: str | None = None) -> None:
        super().show(match, date_text)
        self.league.set(match.league)
        for editor, team in zip(self.teams, (match.home, match.away)):
            editor.show(team)

    def save_texts(self) -> None:
        super().save_texts()
        self.match.league = self.league.get().strip()
        for editor in self.teams:
            editor.save()


class IndividualMatchEditor(MatchEditor):
    match: IndividualMatch

    def __init__(
        self, parent, match: IndividualMatch, competition: IndividualCompetition,
        t: Translator, date_text: str | None,
    ):
        super().__init__(parent, match, competition, t, date_text)
        self.details.columnconfigure(0, weight=4)
        self.name = add_stacked_field(self.details, 0, 0, t("event_name"), match.name, width=44)
        self.riders: dict[int, dict[str, tk.StringVar]] = {}  # by rider number
        # Clubs that are typed in are often whole names rather than codes.
        self.last_width = 14 if competition.is_custom and match.shows_clubs else 7
        table = ttk.Frame(self, style="Page.TFrame")
        table.pack(fill="both", expand=True)
        table.rowconfigure(0, weight=1)
        # The reserves go in a card of their own, at the bottom of the right side.
        main = [rider for rider in match.entrants if rider.number not in competition.reserves]
        reserves = [rider for rider in match.entrants if rider.number in competition.reserves]
        # With reserves one more is on the left, which has one card.
        split = len(match.entrants) // 2 + bool(reserves)
        headings = (
            t("card_rider"), t("racing_number"), t("club" if match.shows_clubs else "country")
        )
        columns = []
        for side in range(2):
            table.columnconfigure(side, weight=1, uniform="side")
            column = ttk.Frame(table, style="Page.TFrame")
            column.grid(row=0, column=side, sticky="nsew", padx=(10 * side, 0))
            columns.append(column)
        left = self._add_riders(columns[0], main[:split], headings)
        if reserves:
            left.pack(fill="both", expand=True)
        else:
            left.pack(fill="x")  # as tall as the one on the right
        self._add_riders(columns[1], main[split:], headings).pack(fill="x")
        if reserves:
            # Against the bottom, so that its rows are level with those on the left.
            card = self._add_riders(columns[1], reserves, (t("reserves"), "", ""))
            card.pack(side="bottom", fill="x", pady=(8, 0))

    def show(self, match: IndividualMatch, date_text: str | None = None) -> None:
        super().show(match, date_text)
        self.name.set(match.name)
        # The boxes are in the order of the screen, not of the numbers.
        for rider in match.entrants:
            for field, variable in self.riders[rider.number].items():
                variable.set(getattr(rider, field))

    def _add_riders(self, parent, riders: list[Rider], headings: tuple) -> ttk.Frame:
        area = ttk.Frame(parent, style="Card.TFrame", padding=(10, 6, 10, 7))
        area.columnconfigure(1, weight=1)
        fields = (("name", 26), ("racing_number", 7), ("country", self.last_width))
        for column, label in enumerate(headings, start=1):
            ttk.Label(area, text=label, style="Field.TLabel").grid(
                row=0, column=column, sticky="w", padx=2
            )
        for row, rider in enumerate(riders, start=1):
            number_badge(area, rider.number).grid(row=row, column=0, sticky="e", padx=(0, 4))
            variables = {}
            for column, (field, width) in enumerate(fields, start=1):
                variables[field] = tk.StringVar(area, getattr(rider, field))
                ttk.Entry(area, textvariable=variables[field], width=width).grid(
                    row=row, column=column, sticky="ew", padx=2, pady=2
                )
            self.riders[rider.number] = variables
        return area

    def save_texts(self) -> None:
        super().save_texts()
        self.match.name = self.name.get().strip()
        for rider in self.match.entrants:
            for field, variable in self.riders[rider.number].items():
                setattr(rider, field, variable.get().strip())


# A new kind of match needs its own editor here.
EDITORS = {TeamMatch: TeamMatchEditor, IndividualMatch: IndividualMatchEditor}


class MatchPage(ttk.Frame):
    """Everything below the header for one match type."""

    def __init__(self, parent, app: "App", competition: Competition):
        super().__init__(parent, style="Page.TFrame", padding=(12, 8))
        self.competition = competition
        t = app.t
        self.url = tk.StringVar(self)
        self.status = tk.StringVar(self)
        self.typed: list[list[Rider]] = []  # also riders that the chosen format has no place for
        self.options = None
        if competition.is_custom:  # nothing to load
            self.options = OPTION_BARS[type(competition)](self, competition, t, self.change_format)
            self.options.pack(fill="x")
        else:
            self._build_source_area(app)

        # Packed before the editor so the buttons stay visible in a small window.
        bottom = ttk.Frame(self, style="Page.TFrame")
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        self.generate_button = ttk.Button(
            bottom, text=t("generate"), command=app.generate,
            style="Big.Primary.TButton", cursor="hand2",
        )
        self.generate_button.pack(side="right")
        preview = ttk.Button(
            bottom, text=t("preview"), command=app.show_preview,
            style="Secondary.TButton", cursor="hand2",
        )
        preview.pack(side="right", padx=(0, 10))
        preview.bind("<ButtonPress-1>", app.remember_focus)  # before the button takes it
        self.clear_button = ttk.Button(
            bottom, text=t("clear"), command=app.clear,
            style="Secondary.TButton", cursor="hand2",
        )
        self.clear_button.pack(side="right", padx=10)
        # Packed last, so that a long message is cut off rather than the buttons.
        status = ttk.Label(bottom, textvariable=self.status, style="Status.TLabel", width=1)
        status.pack(side="left", fill="x", expand=True)
        status.bind("<Configure>", lambda event: status.configure(wraplength=event.width))

        self.t = t
        self.editor: MatchEditor | None = None
        self._build_editor(competition.empty_match())

    def _build_editor(self, match: Match, date_text: str | None = None) -> None:
        editor = EDITORS[type(match)](self, match, self.competition, self.t, date_text)
        if self.editor:
            self.editor.destroy()
        self.editor = editor
        editor.pack(fill="both", expand=True, pady=(8, 0))

    def change_format(self, competition: Competition) -> None:
        """Use another format of a custom match, keeping what has been typed in."""
        before, self.competition = self.competition, competition
        self.options.show(competition)
        self.status.set("")
        if before.empty_match() == competition.empty_match():
            return  # the same boxes, as only the heats differ
        self.editor.save_texts()
        match = self.editor.match
        earlier = self.typed or [[] for _ in match.rider_groups]
        self.typed = [now + old[len(now):] for now, old in zip(match.rider_groups, earlier)]
        self._build_editor(competition.refit(match, self.typed), self.editor.date.get())

    def restore(
        self, competition: Competition, match: Match, date_text: str,
        url: str, typed: list[list[Rider]],
    ) -> None:
        """Take over what the page had before the window was redrawn."""
        self.url.set(url)
        self.typed = typed
        if competition == self.competition:
            self.editor.show(match, date_text)
            return
        self.competition = competition
        self.options.show(competition)
        self._build_editor(match, date_text)

    def clear(self) -> None:
        self.status.set("")
        self.typed = []
        self.editor.show(self.competition.empty_match())

    def _build_source_area(self, app: "App") -> None:
        t = app.t
        area = ttk.Frame(self, style="Card.TFrame", padding=(14, 8, 14, 6))
        area.pack(fill="x")
        area.columnconfigure(1, weight=1)

        ttk.Label(area, text=t("link"), style="Field.TLabel").grid(
            row=0, column=0, sticky="e", padx=(0, 8)
        )
        link = ttk.Entry(area, textvariable=self.url)
        link.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        link.bind("<Return>", lambda _event: self.load_button.invoke())
        self.load_button = ttk.Button(
            area, text=t("load"), command=app.load, style="Primary.TButton", cursor="hand2"
        )
        self.load_button.grid(row=0, column=2, sticky="ew")

        # Links to the pages where the user can find the meetings.
        sites = ttk.Frame(area)
        sites.grid(row=1, column=1, columnspan=2, sticky="w", pady=(3, 0))
        ttk.Label(sites, text=t("supported_sites"), style="Field.TLabel").pack(side="left")
        for scraper in scrapers_for(self.competition):
            source = self.competition.sources[scraper.site]
            for text, url in source.meetings_links(t.language):
                link = ttk.Label(
                    sites, text=text, style="Link.TLabel", cursor="hand2", font=app.link_font
                )
                link.bind("<Button-1>", lambda _event, url=url: webbrowser.open(url))
                link.pack(side="left", padx=(6, 6))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.attributes("-alpha", 0)  # unseen until all of it has been built
        self.iconbitmap(default=str(ICON))  # also used by the dialogs
        style.apply_style(self)
        self.link_font = font.nametofont("TkDefaultFont").copy()
        self.link_font.configure(underline=True)
        self.t = Translator()
        self.competitions = load_competitions()
        self.competition: Competition | None = None  # None: the upcoming meetings
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._busy = False  # while a lineup is loading
        self._saving = False  # while Generate has a window open
        # One worker for each section, so that a slow site does not hold up the others.
        self._calendar_executor = ThreadPoolExecutor(max_workers=len(SECTIONS))
        self._calendars: dict[int, Future] = {}  # position of the section -> its meetings
        self._preview: PreviewWindow | None = None
        self._typing_in: tk.Misc | None = None  # what had the keyboard before Preview was pressed
        with Image.open(ICON) as icon:
            icon.size = (HEADER_ICON_SIZE, HEADER_ICON_SIZE)  # picks that size from the file
            self._header_icon = ImageTk.PhotoImage(icon, master=self)
        self._build()
        # The size stays the same from one screen to another, which avoids flashing.
        width, height = self._largest  # room for the largest page
        # At the top of the screen, so that all of it shows on a small one.
        left = max(0, (self.winfo_screenwidth() - width) // 2)
        self.geometry(f"{width}x{height}+{left}+0")
        self.update_idletasks()
        window = int(self.wm_frame(), 16)
        set_taskbar_identity(window, self.t("app_title"), ICON)
        style.color_title_bar(window)
        self.attributes("-alpha", 1)

    @property
    def page(self) -> MatchPage:
        """The page of the chosen match type."""
        return self._pages[self.competition.id]

    def _build(self) -> None:
        """Draw the window in the current language."""
        self.title(self.t("app_title"))
        self.body = ttk.Frame(self, style="Page.TFrame")
        self.body.pack(fill="both", expand=True)
        self._build_header()
        # The pages share one place, and only the chosen one is shown.
        self._holder = ttk.Frame(self.body, style="Page.TFrame")
        self._holder.pack(fill="both", expand=True)
        self._holder.columnconfigure(0, weight=1)
        self._holder.rowconfigure(0, weight=1)
        # All are built at once, so that switching between them is instant.
        self._pages = {c.id: MatchPage(self._holder, self, c) for c in self.competitions}
        for page in self._pages.values():
            page.grid(row=0, column=0, sticky="nsew")
        self._upcoming: UpcomingView | None = None
        self._add_upcoming()
        self.update_idletasks()  # works out the size that each page needs
        self._largest = (self.winfo_reqwidth(), self.winfo_reqheight())
        self._show_page()

    def _show_page(self) -> None:
        chosen = self.page if self.competition else self._upcoming
        chosen.grid()  # before hiding the other, so that no blank is seen
        chosen.tkraise()
        for page in (*self._pages.values(), self._upcoming):
            if page is not chosen:
                page.grid_remove()

    def _build_header(self) -> None:
        """The app's name is not repeated here, as the title bar shows it."""
        t = self.t
        header = ttk.Frame(self.body, style="Header.TLabel", padding=(14, 6))
        header.pack(fill="x")
        logo = ttk.Label(header, image=self._header_icon, style="Header.TLabel", cursor="hand2")
        logo.pack(side="left")
        logo.bind("<Button-1>", lambda _event: self._go_home())

        ttk.Label(header, text=t("match_type"), style="Header.TLabel").pack(
            side="left", padx=(18, 8)
        )
        self.type_box = Dropdown(
            header,
            # The upcoming meetings come first, above the match types.
            values=[t("upcoming"), *(c.names[t.language] for c in self.competitions)],
            index=self.competitions.index(self.competition) + 1 if self.competition else 0,
            command=self._change_competition,
            width=30,
            headings=self._competition_headings(),
        )
        self.type_box.pack(side="left")

        self.language_box = Dropdown(
            header,
            values=list(t.languages.values()),
            index=list(t.languages).index(t.language),
            # Delayed: redrawing removes this box, so it must finish closing first.
            command=lambda: self.after_idle(self._change_language),
            width=7,
        )
        self.language_box.pack(side="right")
        ttk.Label(header, text=t("language"), style="Header.TLabel").pack(side="right", padx=8)
        style.helmet_stripe(self.body).pack(fill="x")

    def _competition_headings(self) -> dict[int, str]:
        """Position of the first competition of each kind -> name of the kind."""
        headings = {}
        for index, competition in enumerate(self.competitions):
            team = isinstance(competition, TeamCompetition)
            text = self.t("team_matches" if team else "individual_matches")
            if text not in headings.values():
                headings[index + 1] = text  # after "upcoming"
        return headings

    def _add_upcoming(self) -> None:
        sections = []
        for index, section in enumerate(SECTIONS):
            future = self._calendars.get(index)
            # Kept until the app is closed, apart from failures, which are tried again.
            if not future or (future.done() and future.exception()):
                future = self._calendars[index] = self._calendar_executor.submit(section.load)
            sections.append((section, future))
        if self._upcoming:
            self._upcoming.destroy()
        self._upcoming = UpcomingView(
            self._holder, sections, self.t, self._open_meeting, self._refresh_upcoming
        )
        self._upcoming.grid(row=0, column=0, sticky="nsew")

    def _refresh_upcoming(self) -> None:
        self._calendars.clear()
        self._add_upcoming()

    def _open_meeting(self, section: Section, meeting: Meeting) -> None:
        self.competition = next(c for c in self.competitions if c.id == section.competition_id)
        self.type_box.set_current(self.competitions.index(self.competition) + 1)
        page = self.page
        # If its lineup is already there, keep it with whatever was typed in.
        page.editor.save_texts()
        loaded = page.url.get() == meeting.url and any(r.name for r in page.editor.match.riders)
        if not loaded:
            page.editor.show(self.competition.empty_match())
            page.url.set(meeting.url)
            page.status.set("")
        self._show_page()
        if not loaded:
            self.load()

    def _change_language(self) -> None:
        # What has been typed in is carried over to the new pages.
        kept = {}
        for key, page in self._pages.items():
            page.editor.save_texts()
            kept[key] = (
                page.competition, page.editor.match, page.editor.date.get(),
                page.url.get(), page.typed,
            )
        self.t.language = list(self.t.languages)[self.language_box.current()]
        self.body.destroy()
        self._build()
        for key, state in kept.items():
            self._pages[key].restore(*state)
        self.update_idletasks()
        # Only ever grown, if the texts of this language need more room.
        width = max(self.winfo_width(), self._largest[0])
        height = max(self.winfo_height(), self._largest[1])
        self.geometry(f"{width}x{height}")

    def _go_home(self) -> None:
        """The logo shows the upcoming meetings, and reloads them if already there."""
        if self._busy:  # the lineup being loaded belongs to the page on screen
            return
        if self.competition is None:
            self._refresh_upcoming()
        else:
            self.type_box.set_current(0)
            self._change_competition()

    def _change_competition(self) -> None:
        index = self.type_box.current()
        self.competition = self.competitions[index - 1] if index else None
        if not self.competition and any(
            f.done() and f.exception() for f in self._calendars.values()
        ):
            self._add_upcoming()  # tries the failed calendars again
        self._show_page()

    def clear(self) -> None:
        self.page.clear()

    def remember_focus(self, _event=None) -> None:
        self._typing_in = self.focus_lastfor()

    def show_preview(self) -> None:
        typing_in, self._typing_in = self._typing_in, None
        if not typing_in or not typing_in.winfo_exists():  # e.g. pressed with the keyboard
            typing_in = self.focus_lastfor()
        if not self._preview:
            self._preview = PreviewWindow(
                self, self.t, self._preview_content, save=self.generate, can_save=self._can_save
            )
        self._preview.open(typing_in)

    def _preview_content(self) -> Content | None:
        if not self.competition:  # the upcoming meetings are on screen
            return None
        page = self.page
        match, valid_date = page.editor.draft()
        return Content(match, page.competition.heats, valid_date)

    def load(self) -> None:
        page = self.page
        url = page.url.get()
        try:
            scraper = scraper_for(url, self.competition)
        except AppError as error:
            self._show_error(error)
            return
        self._set_busy(True)
        page.status.set(self.t("loading"))
        # Runs in the background so that the window does not freeze.
        future = self._executor.submit(self._fetch, scraper, url, self.competition)
        self._wait_for(future, scraper.riders_only)

    @staticmethod
    def _fetch(scraper: LineupScraper, url: str, competition: Competition) -> Match:
        match = scraper.fetch(url, competition)
        apply_name_swaps(match)
        return match

    def _wait_for(self, future: Future, riders_only: bool) -> None:
        if not future.done():
            self.after(100, self._wait_for, future, riders_only)
            return
        self._set_busy(False)
        page = self.page  # the match type cannot be changed while loading
        page.status.set("")
        try:
            match = future.result()
        except Exception as error:
            self._show_error(error)
            return
        if riders_only:
            # Keep the other details, which may have been typed in already.
            page.editor.save_texts()
            current = page.editor.match
            for rider, loaded in zip(current.riders, match.riders):
                rider.name = loaded.name
                rider.racing_number = loaded.racing_number
                rider.country = loaded.country
            page.editor.show(current, page.editor.date.get())
            page.status.set(self.t("loaded_riders_only"))
            return
        page.editor.show(match)
        page.status.set(self._load_summary(match))

    def _load_summary(self, match: Match) -> str:
        has_riders = any(rider.name for rider in match.riders)
        summary = self.t("loaded" if has_riders else "loaded_no_riders")
        if isinstance(match, TeamMatch):
            if not (match.home.logo and match.away.logo):
                summary += " " + self.t("logos_missing")
        return summary

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        page = self.page
        for button in (page.load_button, page.clear_button, page.generate_button):
            button.state(["disabled" if busy else "!disabled"])
        for box in (self.type_box, self.language_box):
            box.set_enabled(not busy)

    def report_callback_exception(self, _type, error, _traceback) -> None:
        """Without a console, Tk would otherwise hide unexpected errors."""
        self._show_error(error)

    def _show_error(self, error: Exception) -> None:
        if isinstance(error, AppError):
            text = self.t(error.key, **error.params)
        else:
            text = self.t("error_unexpected", reason=repr(error))
        messagebox.showerror(self.t("error"), text, parent=self)

    def _can_save(self) -> bool:
        return bool(self.competition) and not self._busy and not self._saving

    def generate(self) -> None:
        # The preview can still be clicked while the save window is open.
        if not self._can_save():
            return
        self._saving = True
        try:
            self._generate()
        finally:
            self._saving = False

    def _generate(self) -> None:
        page = self.page
        page.status.set("")
        try:
            page.editor.save()
            match = page.editor.match
            pdf = create_race_card(match, page.competition.heats, self.t)
            path = filedialog.asksaveasfilename(
                parent=self,
                title=self.t("save_title"),
                initialfile=suggested_file_name(match),
                defaultextension=".pdf",
                filetypes=[(self.t("pdf_files"), "*.pdf")],
            )
            if not path:
                return
            self._write(Path(path), pdf)
        except AppError as error:
            self._show_error(error)
            return
        page.status.set(self.t("generated", path=Path(path).name))

    @staticmethod
    def _write(path: Path, content: bytes) -> None:
        try:
            path.write_bytes(content)
        except OSError as error:
            raise AppError("error_save", reason=error.strerror) from error
