"""The screen with upcoming meetings: a column for each section."""
import tkinter as tk
from collections.abc import Callable
from concurrent.futures import Future
from tkinter import font as tkfont
from tkinter import ttk

from PIL import Image, ImageTk

from . import style
from .competitions import competition_logo
from .errors import AppError
from .i18n import Translator
from .meetings import Meeting
from .scrapers.ekstraliga import city_of
from .upcoming import Section

CARD_WIDTH = 350
LOGO_SIZE = 52  # team logos
LOGO_ROW = LOGO_SIZE + 4  # with the margin of the labels holding them
BOX_PADDING = 8  # above and below; with this the four matches of a round fill a card
TEAM_WIDTH = 156  # room for a team's name, half a box
EVENT_LOGO = (160, 52)  # the most room a competition's logo takes


class UpcomingView(ttk.Frame):
    def __init__(
        self, parent, sections: list[tuple[Section, Future]], t: Translator,
        on_open: Callable[[Section, Meeting], None], on_refresh: Callable[[], None],
    ):
        super().__init__(parent, style="Page.TFrame", padding=(12, 8))
        self.t = t
        self.on_open = on_open
        self._images = []  # Tk drops images that Python no longer refers to

        bottom = ttk.Frame(self, style="Page.TFrame")
        bottom.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Button(
            bottom, text=t("refresh"), command=on_refresh,
            style="Secondary.TButton", cursor="hand2",
        ).pack(side="right")

        columns = ttk.Frame(self, style="Page.TFrame")
        columns.pack(fill="both", expand=True)
        self._waiting = []
        for index, (section, future) in enumerate(sections):
            columns.columnconfigure(index, minsize=CARD_WIDTH, weight=1, uniform="section")
            body = self._add_card(columns, index, section.title)
            self._waiting.append((section, future, body))
        columns.rowconfigure(0, minsize=300, weight=1)
        self._timer = None
        self._poll()

    def destroy(self) -> None:
        if self._timer:
            self.after_cancel(self._timer)
        super().destroy()

    def _add_card(self, parent, column: int, title: str) -> ttk.Frame:
        card = ttk.Frame(parent, style="Card.TFrame", padding=1)
        card.grid(row=0, column=column, sticky="nsew", padx=(10 if column else 0, 0))
        tk.Label(
            card, text=title.upper(), anchor="w", padx=12, pady=4, font=style.HEADING,
            background=style.BLACK, foreground=style.WHITE,
        ).pack(fill="x")
        body = ttk.Frame(card)
        body.pack(fill="both", expand=True)
        self._add_message(body, self.t("loading"))
        return body

    def _poll(self) -> None:
        """Fill each card as soon as its calendar has arrived."""
        for entry in [entry for entry in self._waiting if entry[1].done()]:
            self._waiting.remove(entry)
            self._fill(*entry)
        self._timer = self.after(100, self._poll) if self._waiting else None

    def _fill(self, section: Section, future: Future, body: ttk.Frame) -> None:
        for child in body.winfo_children():
            child.destroy()
        try:
            meetings = future.result()
        except AppError as error:
            self._add_message(body, self.t(error.key, **error.params))
            return
        except Exception as error:
            self._add_message(body, self.t("error_unexpected", reason=repr(error)))
            return
        if not meetings:
            self._add_message(body, self.t("no_upcoming"))
            return
        rows, wheel = self._scrolling(body)
        for meeting in meetings:
            self._add_meeting(rows, section, meeting)
        self._bind_wheel(body, wheel)

    @staticmethod
    def _scrolling(parent) -> tuple[tk.Frame, Callable[[tk.Event], str]]:
        """A frame that gains a scroll bar if its content is taller than the card.

        Also returns what the mouse wheel does on that card.
        """
        canvas = tk.Canvas(
            parent, background=style.WHITE, highlightthickness=0, width=1, height=1,
        )
        bar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(canvas, background=style.WHITE)
        window = canvas.create_window(0, 0, anchor="nw", window=inner)

        def overflows() -> bool:
            return inner.winfo_reqheight() > canvas.winfo_height() > 1

        def resize(_event=None) -> None:
            canvas.itemconfigure(window, width=canvas.winfo_width())
            canvas.configure(scrollregion=(0, 0, 0, inner.winfo_reqheight()))
            if overflows():
                bar.pack(side="right", fill="y", before=canvas)
            else:
                bar.pack_forget()
                canvas.yview_moveto(0)

        def wheel(event) -> str:
            if overflows():
                canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
            return "break"

        canvas.configure(yscrollincrement=30)
        canvas.bind("<Configure>", resize)
        inner.bind("<Configure>", resize)
        return inner, wheel

    def _bind_wheel(self, widget: tk.Misc, wheel: Callable[[tk.Event], str]) -> None:
        """The wheel is reported to whatever is under the mouse, so bind all of a card.

        Not bind_all: that reaches other windows, and outlives the card.
        """
        widget.bind("<MouseWheel>", wheel)
        for child in widget.winfo_children():
            self._bind_wheel(child, wheel)

    @staticmethod
    def _add_message(parent, text: str) -> None:
        ttk.Label(
            parent, text=text, style="Field.TLabel", padding=12,
            wraplength=CARD_WIDTH - 30,
        ).pack(anchor="w")

    def _add_meeting(self, parent, section: Section, meeting: Meeting) -> None:
        box = tk.Frame(
            parent, background=style.WHITE, cursor="hand2", takefocus=True, padx=6, pady=BOX_PADDING,
            highlightthickness=1, highlightbackground=style.BORDER, highlightcolor=style.BLUE,
        )
        box.pack(fill="x", padx=6, pady=(6, 0))
        # Every meeting's box is the same height, whatever is in it.
        box.configure(height=self._box_height())
        box.pack_propagate(False)
        widgets = [box]

        def add(widget_class, master, **options):
            widget = widget_class(master, background=style.WHITE, **options)
            widgets.append(widget)
            return widget

        def label(master, text, font=style.SMALL, color=style.FIELD_DARK, width=CARD_WIDTH - 40):
            return add(
                tk.Label, master, text=text, font=font, foreground=color,
                justify="center", wraplength=width,
            )

        weekday = self.t("weekdays").split()[meeting.day.weekday()]
        day = f"{weekday} {meeting.day:%d.%m.%Y}"
        details = []
        if meeting.start:
            details.append(f"{meeting.start:%H:%M}")
        if meeting.round:
            details.append(f"{self.t('round')} {meeting.round}")
        details = "   |   ".join(details)
        color = style.BLUE if meeting.ready else style.BLACK

        if len(meeting.names) == 2:  # home on the left, away on the right
            top = add(tk.Frame, box)
            top.pack(fill="x")
            top.columnconfigure((0, 2), weight=1, uniform="logo")
            top.columnconfigure(1, minsize=130)
            top.rowconfigure(0, minsize=LOGO_ROW)  # a wide logo is less tall
            logos = meeting.logos + (None, None)
            for column, path in ((0, logos[0]), (2, logos[1])):
                self._add_image(add, top, style.team_logo(path, LOGO_SIZE)).grid(row=0, column=column)
            label(top, f"{day}\n{details}" if details else day).grid(row=0, column=1)
            teams = add(tk.Frame, box)
            teams.pack(fill="x", pady=(2, 0))
            teams.columnconfigure((0, 1), weight=1, uniform="team")
            for column, (name, side) in enumerate(zip(meeting.names, ("w", "e"))):
                lines = zip(self._two_lines(name), (style.NAME, style.CITY))
                for row, (text, base) in enumerate(lines):
                    add(
                        tk.Label, teams, text=text,
                        font=self._fitting_font(text, base, TEAM_WIDTH), foreground=color,
                        borderwidth=0, padx=0, pady=0,
                    ).grid(row=row, column=column, sticky=side)
        else:
            content = add(tk.Frame, box)  # in the middle of the box
            content.pack(expand=True, fill="x")
            path = competition_logo(section.competition_id)
            if path:
                try:
                    with Image.open(path) as image:
                        logo = image.convert("RGBA")
                    logo.thumbnail(EVENT_LOGO, Image.LANCZOS)
                    self._add_image(add, content, logo).pack()
                except OSError:
                    pass  # listed without it
            label(content, "   |   ".join(filter(None, (day, details)))).pack(fill="x")
            for name in meeting.names:
                font = self._fitting_font(name, style.BOLD, CARD_WIDTH - 40)
                label(content, name, font, color, width=0).pack(fill="x")

        def paint(background: str, border: str) -> None:
            for widget in widgets:
                widget.configure(background=background)
            box.configure(highlightbackground=border)

        def open_meeting(_event=None) -> None:
            self.on_open(section, meeting)

        def leave(event) -> None:
            # Tk also reports leaving when the mouse moves onto the box's own content.
            if not style.is_over(box, event):
                paint(style.WHITE, style.BORDER)

        box.bind("<Enter>", lambda _event: paint(style.PALE_BLUE, style.BLUE))
        box.bind("<Leave>", leave)
        box.bind("<Return>", open_meeting)
        for widget in widgets:
            widget.bind("<ButtonRelease-1>", open_meeting)

    def _box_height(self) -> int:
        """Room for two teams: their logos, two lines of names and the edges."""
        lines = sum(
            tkfont.Font(self, font=font).metrics("linespace") for font in (style.NAME, style.CITY)
        )
        return LOGO_ROW + lines + 2 + 2 * BOX_PADDING + 2 * 1  # gap and border

    @staticmethod
    def _two_lines(name: str) -> tuple[str, str]:
        """Sponsor and club above the city, so that every box is equally tall."""
        city = city_of(name)
        club = name.removesuffix(city).strip()
        return (club, city) if club else (city, "")

    def _fitting_font(self, text: str, base: tuple[str, int], width: int) -> tuple[str, int]:
        """Smaller for a name too long to fit half a box, rather than wrapping it."""
        family, size = base
        while size > 7 and tkfont.Font(self, family=family, size=size).measure(text) > width:
            size -= 1
        return family, size

    def _add_image(self, add, master, image: Image.Image) -> tk.Label:
        photo = ImageTk.PhotoImage(image, master=self)
        self._images.append(photo)
        return add(tk.Label, master, image=photo)
