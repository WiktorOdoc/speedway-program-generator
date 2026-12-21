import tkinter as tk
import webbrowser
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk

from PIL import Image, ImageTk  # Pillow is installed along with ReportLab

from . import DATA_DIR, style
from .competitions import Competition, IndividualCompetition, TeamCompetition, load_competitions
from .dropdown import Dropdown
from .errors import AppError
from .i18n import Translator
from .models import IndividualMatch, Match, Rider, Team, TeamMatch
from .name_swaps import apply_name_swaps
from .race_card import create_race_card, suggested_file_name
from .scrapers import LineupScraper, scraper_for, scrapers_for
from .taskbar import set_taskbar_identity

ICON = DATA_DIR / "icon.ico"
LOGO_SIZE = 64  # team logos
HEADER_ICON_SIZE = 48
DATE_FORMAT = "%d.%m.%Y %H:%M"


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
        self._add_heading(title, color, helmets)
        body = ttk.Frame(self, padding=(12, 6, 12, 10))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        self._add_top(body, t)
        self.riders = []
        for row, rider in enumerate(team.riders, start=1):
            variable = tk.StringVar(body, rider.name)
            number_badge(body, rider.number).grid(row=row, column=0, sticky="e", padx=(0, 8))
            ttk.Entry(body, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=1)
            self.riders.append(variable)

    def _add_top(self, parent, t: Translator) -> None:
        """The logo, with the team's name, coach and manager beside it."""
        top = ttk.Frame(parent)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        top.columnconfigure(1, weight=1)
        self._add_logo(top)
        fields = ttk.Frame(top)
        fields.grid(row=0, column=1, sticky="ew")
        fields.columnconfigure((1, 3), weight=1)
        self.name = add_field(fields, 0, t("team_name"), self.team.name, span=3)
        # Side by side, so that the window does not get taller.
        self.coach = add_field(fields, 1, t("coach"), self.team.coach, width=19)
        self.manager = add_field(fields, 1, t("manager"), self.team.manager, column=2, width=19)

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
        logo = style.empty_shield(LOGO_SIZE)
        if self.team.logo:
            try:
                with Image.open(self.team.logo) as image:
                    logo = image.convert("RGBA")
                logo.thumbnail((LOGO_SIZE, LOGO_SIZE), Image.LANCZOS)
            except OSError:
                pass  # the shield stays
        # Kept on self: Tk drops images that Python no longer refers to.
        self._image = ImageTk.PhotoImage(logo, master=self)
        ttk.Label(area, image=self._image).pack(expand=True)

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
            date_text = match.date.strftime(DATE_FORMAT) if match.date else ""
        # Column 0 is left for what a subclass adds before these.
        self.details = ttk.Frame(self, style="Card.TFrame", padding=(10, 6, 10, 8))
        self.details.pack(fill="x", pady=(0, 8))
        self.details.columnconfigure(2, weight=1)
        self.date = add_stacked_field(
            self.details, 0, 1, f"{t('date')} ({t('date_hint')})", date_text, width=18
        )
        self.stadium = add_stacked_field(self.details, 0, 2, t("stadium"), match.stadium, width=30)
        self.round = add_stacked_field(self.details, 0, 3, t("round"), match.round, width=8)

    def save_texts(self) -> None:
        """Save everything except the date, which may be half-typed."""
        self.match.stadium = self.stadium.get().strip()
        self.match.round = self.round.get().strip()

    def save(self) -> None:
        text = self.date.get().strip()
        try:
            date = datetime.strptime(text, DATE_FORMAT) if text else None
        except ValueError:
            raise AppError("error_bad_date", value=text) from None
        self.save_texts()
        self.match.date = date


class TeamMatchEditor(MatchEditor):
    match: TeamMatch

    def __init__(
        self, parent, match: TeamMatch, competition: Competition,
        t: Translator, date_text: str | None,
    ):
        super().__init__(parent, match, competition, t, date_text)
        self.league = add_stacked_field(self.details, 0, 0, t("league"), match.league, width=22)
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
        self.riders: list[dict[str, tk.StringVar]] = []
        table = ttk.Frame(self, style="Page.TFrame")
        table.pack(fill="both", expand=True)
        table.rowconfigure(0, weight=1)
        # The reserves go in a card of their own, at the bottom of the right side.
        main = [rider for rider in match.entrants if rider.number not in competition.reserves]
        reserves = [rider for rider in match.entrants if rider.number in competition.reserves]
        split = len(match.entrants) // 2 + 1  # one more on the left, which has one card
        headings = (
            t("card_rider"), t("racing_number"), t("club" if match.shows_clubs else "country")
        )
        columns = []
        for side in range(2):
            table.columnconfigure(side, weight=1, uniform="side")
            column = ttk.Frame(table, style="Page.TFrame")
            column.grid(row=0, column=side, sticky="nsew", padx=(10 * side, 0))
            columns.append(column)
        self._add_riders(columns[0], main[:split], headings).pack(fill="both", expand=True)
        self._add_riders(columns[1], main[split:], headings).pack(fill="x")
        if reserves:
            # Against the bottom, so that its rows are level with those on the left.
            card = self._add_riders(columns[1], reserves, (t("reserves"), "", ""))
            card.pack(side="bottom", fill="x", pady=(8, 0))

    def _add_riders(self, parent, riders: list[Rider], headings: tuple) -> ttk.Frame:
        area = ttk.Frame(parent, style="Card.TFrame", padding=(10, 6, 10, 7))
        area.columnconfigure(1, weight=1)
        fields = (("name", 26), ("racing_number", 7), ("country", 7))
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
            self.riders.append(variables)
        return area

    def save_texts(self) -> None:
        super().save_texts()
        self.match.name = self.name.get().strip()
        for rider, variables in zip(self.match.entrants, self.riders):
            for field, variable in variables.items():
                setattr(rider, field, variable.get().strip())


# A new kind of match needs its own editor here.
EDITORS = {TeamMatch: TeamMatchEditor, IndividualMatch: IndividualMatchEditor}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.iconbitmap(default=str(ICON))  # also used by the dialogs
        style.apply_style(self)
        self.t = Translator()
        self.competitions = load_competitions()
        self.competition = self.competitions[0]
        self.match: Match = self.competition.empty_match()
        self.url = tk.StringVar(self)
        # What was on screen for the other match types, until the app is closed:
        # competition id -> (match, date as typed, link).
        self._kept: dict[str, tuple[Match, str, str]] = {}
        self.status = tk.StringVar(self)
        self._executor = ThreadPoolExecutor(max_workers=1)
        with Image.open(ICON) as icon:
            icon.size = (HEADER_ICON_SIZE, HEADER_ICON_SIZE)  # picks that size from the file
            self._header_icon = ImageTk.PhotoImage(icon, master=self)
        self._build()
        self.update_idletasks()  # creates the window and works out its size
        # At the top of the screen, so that all of it shows on a small one.
        self.geometry(f"+{max(0, (self.winfo_screenwidth() - self.winfo_reqwidth()) // 2)}+0")
        window = int(self.wm_frame(), 16)
        set_taskbar_identity(window, self.t("app_title"), ICON)
        style.color_title_bar(window)

    def _build(self, date_text: str | None = None) -> None:
        """Draw the window in the current language."""
        t = self.t
        self.title(t("app_title"))
        self.body = ttk.Frame(self, style="Page.TFrame")
        self.body.pack(fill="both", expand=True)
        self._build_header()
        self.content = ttk.Frame(self.body, style="Page.TFrame", padding=(12, 8))
        self.content.pack(fill="both", expand=True)
        self._build_source_area()

        # Packed before the editor so the buttons stay visible in a small window.
        bottom = ttk.Frame(self.content, style="Page.TFrame")
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        self.generate_button = ttk.Button(
            bottom, text=t("generate"), command=self.generate,
            style="Big.Primary.TButton", cursor="hand2",
        )
        self.generate_button.pack(side="right")
        self.clear_button = ttk.Button(
            bottom, text=t("clear"), command=self.clear,
            style="Secondary.TButton", cursor="hand2",
        )
        self.clear_button.pack(side="right", padx=10)
        # Packed last, so that a long message is cut off rather than the buttons.
        status = ttk.Label(
            bottom, textvariable=self.status, style="Status.TLabel", width=1
        )
        status.pack(side="left", fill="x", expand=True)
        status.bind("<Configure>", lambda event: status.configure(wraplength=event.width))

        self.editor = None
        self._show_match(date_text)

    def _build_header(self) -> None:
        """The app's name is not repeated here, as the title bar shows it."""
        t = self.t
        header = ttk.Frame(self.body, style="Header.TLabel", padding=(14, 6))
        header.pack(fill="x")
        ttk.Label(header, image=self._header_icon, style="Header.TLabel").pack(side="left")

        ttk.Label(header, text=t("match_type"), style="Header.TLabel").pack(
            side="left", padx=(18, 8)
        )
        self.type_box = Dropdown(
            header,
            values=[c.names[t.language] for c in self.competitions],
            index=self.competitions.index(self.competition),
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

    def _build_source_area(self) -> None:
        t = self.t
        area = ttk.Frame(self.content, style="Card.TFrame", padding=(14, 8, 14, 6))
        area.pack(fill="x")
        area.columnconfigure(1, weight=1)

        ttk.Label(area, text=t("link"), style="Field.TLabel").grid(
            row=0, column=0, sticky="e", padx=(0, 8)
        )
        link = ttk.Entry(area, textvariable=self.url)
        link.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        link.bind("<Return>", lambda _event: self.load_button.invoke())
        self.load_button = ttk.Button(
            area, text=t("load"), command=self.load, style="Primary.TButton", cursor="hand2"
        )
        self.load_button.grid(row=0, column=2, sticky="ew")
        self.link_font = font.nametofont("TkDefaultFont").copy()
        self.link_font.configure(underline=True)
        self.sites_area = ttk.Frame(area)
        self.sites_area.grid(row=1, column=1, columnspan=2, sticky="w", pady=(3, 0))
        self._show_sites()

    def _competition_headings(self) -> dict[int, str]:
        """Position of the first competition of each kind -> name of the kind."""
        headings = {}
        for index, competition in enumerate(self.competitions):
            team = isinstance(competition, TeamCompetition)
            text = self.t("team_matches" if team else "individual_matches")
            if text not in headings.values():
                headings[index] = text
        return headings

    def _show_sites(self) -> None:
        """Links to the pages where the user can find the meetings."""
        for child in self.sites_area.winfo_children():
            child.destroy()
        ttk.Label(
            self.sites_area, text=self.t("supported_sites"), style="Field.TLabel"
        ).pack(side="left")
        links = [
            link
            for scraper in scrapers_for(self.competition)
            for link in self.competition.sources[scraper.site].meetings_links(self.t.language)
        ]
        for text, url in links:
            link = ttk.Label(
                self.sites_area, text=text,
                style="Link.TLabel", cursor="hand2", font=self.link_font,
            )
            link.bind("<Button-1>", lambda _event, url=url: webbrowser.open(url))
            link.pack(side="left", padx=(6, 6))

    def _show_match(self, date_text: str | None = None) -> None:
        if self.editor:
            self.editor.destroy()
        self.editor = EDITORS[type(self.match)](
            self.content, self.match, self.competition, self.t, date_text
        )
        self.editor.pack(fill="both", expand=True, pady=(8, 0))

    def _change_language(self) -> None:
        self.editor.save_texts()
        date_text = self.editor.date.get()
        self.t.language = list(self.t.languages)[self.language_box.current()]
        self.status.set("")
        self.body.destroy()
        self._build(date_text)

    def _change_competition(self) -> None:
        chosen = self.competitions[self.type_box.current()]
        if chosen is self.competition:
            return
        self.editor.save_texts()
        self._kept[self.competition.id] = (self.match, self.editor.date.get(), self.url.get())
        self.competition = chosen
        self.match, date_text, url = self._kept.get(chosen.id) or (chosen.empty_match(), None, "")
        self.url.set(url)
        self.status.set("")
        self._show_sites()
        self._show_match(date_text)

    def clear(self) -> None:
        self.match = self.competition.empty_match()
        self.status.set("")
        self._show_match()

    def load(self) -> None:
        url = self.url.get()
        try:
            scraper = scraper_for(url, self.competition)
        except AppError as error:
            self._show_error(error)
            return
        self._set_busy(True)
        self.status.set(self.t("loading"))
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
        self.status.set("")
        try:
            match = future.result()
        except Exception as error:
            self._show_error(error)
            return
        if riders_only:
            # Keep the other details, which may have been typed in already.
            self.editor.save_texts()
            for rider, loaded in zip(self.match.riders, match.riders):
                rider.name = loaded.name
                rider.racing_number = loaded.racing_number
                rider.country = loaded.country
            self._show_match(self.editor.date.get())
            self.status.set(self.t("loaded_riders_only"))
            return
        self.match = match
        self._show_match()
        self.status.set(self._load_summary())

    def _load_summary(self) -> str:
        has_riders = any(rider.name for rider in self.match.riders)
        summary = self.t("loaded" if has_riders else "loaded_no_riders")
        if isinstance(self.match, TeamMatch):
            if not (self.match.home.logo and self.match.away.logo):
                summary += " " + self.t("logos_missing")
        return summary

    def _set_busy(self, busy: bool) -> None:
        for button in (self.load_button, self.clear_button, self.generate_button):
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

    def generate(self) -> None:
        self.status.set("")
        try:
            self.editor.save()
            pdf = create_race_card(self.match, self.competition.heats, self.t)
            path = filedialog.asksaveasfilename(
                parent=self,
                title=self.t("save_title"),
                initialfile=suggested_file_name(self.match),
                defaultextension=".pdf",
                filetypes=[(self.t("pdf_files"), "*.pdf")],
            )
            if not path:
                return
            self._write(Path(path), pdf)
        except AppError as error:
            self._show_error(error)
            return
        self.status.set(self.t("generated", path=Path(path).name))

    @staticmethod
    def _write(path: Path, content: bytes) -> None:
        try:
            path.write_bytes(content)
        except OSError as error:
            raise AppError("error_save", reason=error.strerror) from error
