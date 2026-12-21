import tkinter as tk
import webbrowser
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk

from . import DATA_DIR
from .competitions import Competition, load_competitions
from .errors import AppError
from .i18n import Translator
from .models import IndividualMatch, Match, Rider, Team, TeamMatch
from .name_swaps import apply_name_swaps
from .race_card import create_race_card, suggested_file_name
from .scrapers import LineupScraper, scraper_for, scrapers_for
from .taskbar import set_taskbar_identity

ICON = DATA_DIR / "icon.ico"
LOGO_HEIGHT = 132
DATE_FORMAT = "%d.%m.%Y %H:%M"


def add_field(parent, row: int, label: str, value: str) -> tk.StringVar:
    """Add a labelled text box and return its variable."""
    variable = tk.StringVar(parent, value)
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky="e", padx=(0, 6))
    ttk.Entry(parent, textvariable=variable, width=36).grid(
        row=row, column=1, sticky="ew", pady=2
    )
    return variable


class TeamEditor(ttk.LabelFrame):
    """Editable name, riders and coach of one team."""

    def __init__(self, parent, title: str, team: Team, t: Translator):
        super().__init__(parent, text=title, padding=10)
        self.team = team
        self.columnconfigure(1, weight=1)
        self._add_logo()
        self.name = add_field(self, 1, t("team_name"), team.name)
        self.riders = [
            add_field(self, row, f"{rider.number}.", rider.name)
            for row, rider in enumerate(team.riders, start=2)
        ]
        self.coach = add_field(self, 2 + len(team.riders), t("coach"), team.coach)

    def _add_logo(self) -> None:
        # The space is kept without a logo too, so the window does not jump.
        area = ttk.Frame(self, height=LOGO_HEIGHT)
        area.grid(row=0, column=0, columnspan=2, sticky="ew")
        area.pack_propagate(False)
        if self.team.logo:
            try:
                # Kept on self: Tk drops images that Python no longer refers to.
                self._image = tk.PhotoImage(master=self, file=str(self.team.logo))
            except tk.TclError:
                return
            ttk.Label(area, image=self._image).pack()

    def save(self) -> None:
        self.team.name = self.name.get().strip()
        self.team.coach = self.coach.get().strip()
        for rider, variable in zip(self.team.riders, self.riders):
            rider.name = variable.get().strip()


class MatchEditor(ttk.Frame):
    """Edits what every match has. Subclasses add the riders."""

    def __init__(self, parent, match: Match, t: Translator, date_text: str | None):
        super().__init__(parent)
        self.match = match
        if date_text is None:
            date_text = match.date.strftime(DATE_FORMAT) if match.date else ""
        self.details = ttk.Frame(self)
        self.details.pack(fill="x", pady=(0, 10))
        self.details.columnconfigure(1, weight=1)
        self.date = add_field(self.details, 1, f"{t('date')} ({t('date_hint')})", date_text)
        self.stadium = add_field(self.details, 2, t("stadium"), match.stadium)
        self.round = add_field(self.details, 3, t("round"), match.round)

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

    def __init__(self, parent, match: TeamMatch, t: Translator, date_text: str | None):
        super().__init__(parent, match, t, date_text)
        teams = ttk.Frame(self)
        teams.pack(fill="both", expand=True)
        teams.columnconfigure((0, 1), weight=1, uniform="team")
        self.teams = [
            TeamEditor(teams, t("home"), match.home, t),
            TeamEditor(teams, t("away"), match.away, t),
        ]
        for column, editor in enumerate(self.teams):
            editor.grid(row=0, column=column, sticky="nsew", padx=4)

    def save_texts(self) -> None:
        super().save_texts()
        for editor in self.teams:
            editor.save()


class IndividualMatchEditor(MatchEditor):
    match: IndividualMatch

    def __init__(self, parent, match: IndividualMatch, t: Translator, date_text: str | None):
        super().__init__(parent, match, t, date_text)
        self.name = add_field(self.details, 0, t("event_name"), match.name)
        self.riders: list[dict[str, tk.StringVar]] = []
        table = ttk.Frame(self)
        table.pack(fill="both", expand=True)
        half = (len(match.entrants) + 1) // 2
        for side in range(2):
            self._add_riders(table, side, match.entrants[side * half : (side + 1) * half], t)

    def _add_riders(self, table, side: int, riders: list[Rider], t: Translator) -> None:
        area = ttk.Frame(table)
        area.grid(row=0, column=side, sticky="new", padx=6)
        table.columnconfigure(side, weight=1, uniform="side")
        area.columnconfigure(1, weight=1)
        fields = (
            ("name", t("card_rider"), 26),
            ("racing_number", t("racing_number"), 7),
            ("country", t("country"), 7),
        )
        for column, (_, label, _) in enumerate(fields, start=1):
            ttk.Label(area, text=label).grid(row=0, column=column, sticky="w", padx=2)
        for row, rider in enumerate(riders, start=1):
            ttk.Label(area, text=f"{rider.number}.").grid(row=row, column=0, sticky="e")
            variables = {}
            for column, (field, _, width) in enumerate(fields, start=1):
                variables[field] = tk.StringVar(area, getattr(rider, field))
                ttk.Entry(area, textvariable=variables[field], width=width).grid(
                    row=row, column=column, sticky="ew", padx=2, pady=2
                )
            self.riders.append(variables)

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
        self.t = Translator()
        self.competitions = load_competitions()
        self.competition = self.competitions[0]
        self.match: Match = self.competition.empty_match()
        self.url = tk.StringVar(self)
        self.status = tk.StringVar(self)
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._build()
        self.update_idletasks()  # creates the window that the taskbar knows
        set_taskbar_identity(int(self.wm_frame(), 16), self.t("app_title"), ICON)

    def _build(self, date_text: str | None = None) -> None:
        """Draw the window in the current language."""
        t = self.t
        self.title(t("app_title"))
        self.body = ttk.Frame(self, padding=12)
        self.body.pack(fill="both", expand=True)
        self._build_source_area()

        # Packed before the editor so the buttons stay visible in a small window.
        bottom = ttk.Frame(self.body)
        bottom.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Label(bottom, textvariable=self.status).pack(side="left")
        self.generate_button = ttk.Button(bottom, text=t("generate"), command=self.generate)
        self.generate_button.pack(side="right")
        self.clear_button = ttk.Button(bottom, text=t("clear"), command=self.clear)
        self.clear_button.pack(side="right", padx=6)

        self.editor = None
        self._show_match(date_text)

    def _build_source_area(self) -> None:
        t = self.t
        area = ttk.Frame(self.body)
        area.pack(fill="x")
        area.columnconfigure(1, weight=1)

        ttk.Label(area, text=t("match_type")).grid(row=0, column=0, sticky="e", padx=(0, 6))
        self.type_box = ttk.Combobox(
            area,
            state="readonly",
            width=34,
            values=[c.names[t.language] for c in self.competitions],
        )
        self.type_box.current(self.competitions.index(self.competition))
        self.type_box.bind("<<ComboboxSelected>>", self._change_competition)
        self.type_box.grid(row=0, column=1, sticky="w")

        ttk.Label(area, text=t("language")).grid(row=0, column=2, sticky="e", padx=6)
        self.language_box = ttk.Combobox(
            area, state="readonly", width=10, values=list(t.languages.values())
        )
        self.language_box.current(list(t.languages).index(t.language))
        # Delayed: redrawing removes this box, so it must finish closing first.
        self.language_box.bind(
            "<<ComboboxSelected>>", lambda _event: self.after_idle(self._change_language)
        )
        self.language_box.grid(row=0, column=3)

        ttk.Label(area, text=t("link")).grid(row=1, column=0, sticky="e", padx=(0, 6))
        link = ttk.Entry(area, textvariable=self.url)
        link.grid(row=1, column=1, columnspan=2, sticky="ew", pady=6, padx=(0, 6))
        link.bind("<Return>", lambda _event: self.load_button.invoke())
        self.load_button = ttk.Button(area, text=t("load"), command=self.load)
        self.load_button.grid(row=1, column=3, sticky="ew")
        self.link_font = font.nametofont("TkDefaultFont").copy()
        self.link_font.configure(underline=True)
        self.sites_area = ttk.Frame(area)
        self.sites_area.grid(row=2, column=1, columnspan=3, sticky="w")
        self._show_sites()

    def _show_sites(self) -> None:
        """Links to the pages where the user can find the meetings."""
        for child in self.sites_area.winfo_children():
            child.destroy()
        ttk.Label(self.sites_area, text=self.t("supported_sites")).pack(side="left")
        for scraper in scrapers_for(self.competition):
            url = self.competition.sources[scraper.site].meetings_url(self.t.language)
            link = ttk.Label(
                self.sites_area, text=scraper.site,
                foreground="#0563C1", cursor="hand2", font=self.link_font,
            )
            link.bind("<Button-1>", lambda _event, url=url: webbrowser.open(url))
            link.pack(side="left", padx=(6, 0))

    def _show_match(self, date_text: str | None = None) -> None:
        if self.editor:
            self.editor.destroy()
        self.editor = EDITORS[type(self.match)](self.body, self.match, self.t, date_text)
        self.editor.pack(fill="both", expand=True, pady=(12, 0))

    def _change_language(self) -> None:
        self.editor.save_texts()
        date_text = self.editor.date.get()
        self.t.language = list(self.t.languages)[self.language_box.current()]
        self.status.set("")
        self.body.destroy()
        self._build(date_text)

    def _change_competition(self, _event) -> None:
        chosen = self.competitions[self.type_box.current()]
        if chosen is not self.competition:
            self.competition = chosen
            self.url.set("")
            self._show_sites()
            self.clear()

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
            box.configure(state="disabled" if busy else "readonly")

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
