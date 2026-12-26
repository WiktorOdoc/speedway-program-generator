"""A window showing the race card as it will be generated, updated while typing.

It shows the real PDF, so it cannot differ from the generated one. That is drawn
by pypdfium2, which only the preview needs: the app also works without it.

All is done on Tk's thread, in a pause in typing. Neither Tk nor ReportLab's
fonts can safely be shared with another thread, and a card takes a split second.
"""
import math
import time
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from tkinter import font

from PIL import Image, ImageTk

from . import DATA_DIR, style
from .errors import AppError
from .i18n import Translator
from .models import Heat, Match
from .race_card import create_race_card
from .race_card.base import PAGE_HEIGHT, PAGE_WIDTH

POLL = 60  # milliseconds between looks for changes
PAUSE = 0.15  # seconds without a change before the card is drawn again
LONGEST_WAIT = 0.7  # seconds, when changes keep coming
PADDING = 8  # around the page
SMALLEST = (240, 180)  # of the window
FIRST_WIDTH = (340, 900)  # the least and the most, when first opened beside the app
OVER_APP_WIDTH = 480  # when first opened where there is no room beside it
GAP = 12  # around the window when first opened
TASKBAR = 48  # left free at the bottom of the screen
ZOOM_STEP = 1.2  # for one notch of the mouse wheel
WHEEL_NOTCH = 120  # what Windows reports for one; touchpads report less at a time
MOST_ZOOM = 8  # times the page that fits the window


@dataclass(frozen=True)
class Content:
    match: Match  # a copy, so that later changes can be noticed
    heats: tuple[Heat, ...]
    valid_date: bool = True


def page_size(width: int, height: int) -> tuple[int, int]:
    """The largest page that fits in this room, in pixels."""
    scale = min(width / PAGE_WIDTH, height / PAGE_HEIGHT)
    return max(1, round(PAGE_WIDTH * scale)), max(1, round(PAGE_HEIGHT * scale))


@dataclass(frozen=True)
class View:
    """Where the page is in the window, in pixels. It can reach outside when zoomed in."""

    zoom: float  # 1 is the whole page fitted to the window
    left: float
    top: float
    width: int
    height: int

    @classmethod
    def fitted(cls, window: tuple[int, int]) -> "View":
        width, height = page_size(*(side - 2 * PADDING for side in window))
        return cls(1.0, (window[0] - width) // 2, (window[1] - height) // 2, width, height)

    def zoomed(self, window: tuple[int, int], zoom: float, cursor: tuple[int, int]) -> "View":
        """With what is under the cursor staying there, as far as the page's edges allow."""
        fitted = View.fitted(window)
        zoom = min(zoom, MOST_ZOOM)
        if zoom <= 1.001:  # as far out as it goes, allowing for rounding
            return fitted
        width = round(fitted.width * zoom)
        height = round(fitted.height * zoom)

        def start(room: int, point: int, before: float, length: int, new_length: int) -> float:
            if new_length <= room - 2 * PADDING:  # all of it fits this way
                return (room - new_length) // 2
            part = min(1.0, max(0.0, (point - before) / length))  # how far along the page
            return min(PADDING, max(room - PADDING - new_length, point - part * new_length))

        left = start(window[0], cursor[0], self.left, self.width, width)
        top = start(window[1], cursor[1], self.top, self.height, height)
        return View(zoom, left, top, width, height)

    def visible(self, window: tuple[int, int]) -> tuple[int, int, int, int]:
        """The part of the page inside the window: left, top, right and bottom."""
        left, top = round(self.left), round(self.top)
        return (
            max(0, -left), max(0, -top),
            min(self.width, window[0] - left), min(self.height, window[1] - top),
        )


def page_image(pdf: bytes, size: tuple[int, int]) -> Image.Image:
    """The first page of a PDF as a picture. Raises ImportError without pypdfium2."""
    return page_part(pdf, size, (0, 0, *size))


def page_part(
    pdf: bytes, size: tuple[int, int], box: tuple[int, int, int, int]
) -> Image.Image:
    """A part of the page as it looks at that size, without drawing the rest of it."""
    import pypdfium2  # here, so that the rest of the app works without it

    left, top, right, bottom = box
    document = pypdfium2.PdfDocument(pdf)
    try:
        page = document[0]
        # pypdfium2 rounds up, so half a pixel less gives exactly the pixels meant.
        scale = (size[0] - 0.5) / page.get_width()
        full_height = math.ceil(page.get_height() * scale)  # can be a pixel from size[1]
        cut = (left, full_height - min(bottom, full_height), size[0] - right, top)
        crop = tuple((pixels - 0.5) / scale if pixels > 0 else 0 for pixels in cut)
        bitmap = page.render(scale=scale, crop=crop)
        image = bitmap.to_pil().convert("RGB")  # a copy, as the bitmap is closed
        bitmap.close()
        page.close()
    finally:
        document.close()
    wanted = (right - left, bottom - top)
    return image if image.size == wanted else image.resize(wanted)


class PreviewWindow(tk.Toplevel):
    """Closing only hides it, so that it opens again where it was."""

    def __init__(
        self, app: tk.Tk, t: Translator, get_content: Callable[[], Content | None],
        save: Callable[[], None], can_save: Callable[[], bool],
    ):
        """`get_content` gives what is on screen, or None if that is not a match.

        `save` is offered on a right click while `can_save` allows it.
        """
        super().__init__(app, background=style.PAGE)
        self.withdraw()  # until it has been placed
        self.app = app
        self.t = t
        self.get_content = get_content
        self.can_save = can_save
        self.transient(app)  # stays above the app, but not above other programs
        self.minsize(*SMALLEST)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())
        self.canvas = tk.Canvas(self, background=style.PAGE, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._resized)
        self.canvas.bind("<MouseWheel>", self._wheel)
        self._menu = tk.Menu(self, tearoff=False)
        # After the menu has gone, as saving opens a window of its own.
        self._menu.add_command(command=lambda: self.after_idle(save))
        self.canvas.bind("<ButtonRelease-3>", self._show_menu)  # on release, as usual in Windows

        self._timer: str | None = None
        self._placed = False
        self._seen = self._drawn = None  # what was on screen at the last look, and when last drawn
        self._changed = self._waiting_since = 0.0
        self._card = self._pdf = None  # the PDF, and what it was made from
        self._image: Image.Image | None = None
        self._photo: ImageTk.PhotoImage | None = None
        self._message = self._note = ""
        self._view: View | None = None  # None while the whole page is shown
        self._repaint: str | None = None

    def open(self, typing_in: tk.Misc) -> None:
        """`typing_in` gets the keyboard back, so that typing can simply go on."""
        if not self._placed:
            self.geometry(self._first_geometry())
            self._placed = True
        self.title(self.t("preview"))
        self.deiconify()
        self.lift()
        self.update_idletasks()  # gives the window its size and its handle
        style.color_title_bar(int(self.wm_frame(), 16))
        self._drawn = self._card = None  # e.g. pypdfium2 may have been installed since
        self._update()
        if self._timer is None:
            self._timer = self.after(POLL, self._tick)
        typing_in.focus_force()

    def close(self) -> None:
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = None
        self._view = None  # it opens with the whole page
        self.withdraw()

    def _resized(self, _event: tk.Event) -> None:
        self._view = None  # another size shows the whole page again
        self._paint()

    def _is_selected(self) -> bool:
        # Asked of Tk, as focus_get() fails on the widgets that Tk makes itself.
        return f"{self.tk.call('focus')}.".startswith(f"{self}.")

    def _wheel(self, event: tk.Event) -> str:
        """Zoom towards the cursor, and out no further than the whole page."""
        if self._image and self._is_selected():
            window = self.canvas.winfo_width(), self.canvas.winfo_height()
            view = self._view or View.fitted(window)
            zoom = view.zoom * ZOOM_STEP ** (event.delta / WHEEL_NOTCH)
            view = view.zoomed(window, zoom, (event.x, event.y))
            self._view = view if view.zoom > 1 else None
            if not self._repaint:  # once for all the notches that have come in
                self._repaint = self.after_idle(self._paint)
        return "break"

    def _show_menu(self, event: tk.Event) -> None:
        if not self.can_save():
            return
        self._menu.entryconfigure(0, label=self.t("save_as"))  # in the current language
        try:
            self._menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._menu.grab_release()

    def _first_geometry(self) -> str:
        """Right of, below or left of the app, where it is largest, or else over it."""
        app = self.app
        least, most = FIRST_WIDTH
        screen = self.winfo_screenwidth()
        floor = self.winfo_screenheight() - TASKBAR
        title_bar = app.winfo_rooty() - app.winfo_y()
        left, top = app.winfo_rootx(), max(0, app.winfo_y())
        right = left + app.winfo_width() + GAP
        below = app.winfo_rooty() + app.winfo_height() + GAP
        low_room = max(0, floor - below - title_bar - 2 * PADDING)
        low_width = min(most, round(low_room * PAGE_WIDTH / PAGE_HEIGHT) + 2 * PADDING)
        side_width = min(most, left - 2 * GAP)
        places = [  # width, x, y
            (min(most, screen - right - GAP), right, top),
            (low_width, left + app.winfo_width() - low_width, below),
            (side_width, left - GAP - side_width, top),
        ]
        width, x, y = max(places, key=lambda place: place[0])
        if width < least:
            width = OVER_APP_WIDTH
            x, y = screen - width - GAP, top + title_bar + 70  # below the app's header
        height = round((width - 2 * PADDING) * PAGE_HEIGHT / PAGE_WIDTH) + 2 * PADDING
        return f"{width}x{height}+{x}+{y}"

    def _tick(self) -> None:
        self._timer = self.after(POLL, self._tick)  # first, so that an error cannot stop it
        self._update_after_pause()

    def _state(self) -> tuple:
        """Everything that the picture depends on."""
        try:
            theme = (DATA_DIR / "theme.toml").stat().st_mtime_ns
        except OSError:
            theme = None
        room = [
            max(1, side - 2 * PADDING)
            for side in (self.canvas.winfo_width(), self.canvas.winfo_height())
        ]
        return self.get_content(), self.t.language, theme, page_size(*room)

    def _update_after_pause(self) -> None:
        state, now = self._state(), time.monotonic()
        if state == self._drawn:
            self._seen = state
            self._waiting_since = 0.0
            return
        if state != self._seen:
            self._seen, self._changed = state, now
        self._waiting_since = self._waiting_since or now
        if now - self._changed >= PAUSE or now - self._waiting_since >= LONGEST_WAIT:
            self._update(state)

    def _update(self, state: tuple | None = None) -> None:
        state = state or self._state()
        self._drawn = self._seen = state
        self._waiting_since = 0.0
        content, language, theme, size = state
        self.title(self.t("preview"))
        self._message = self._note = ""
        if content is None:
            self._image = None
            self._message = self.t("preview_no_match")
        else:
            try:
                card = content.match, content.heats, language, theme
                if card != self._card:  # not when only the size has changed
                    self._pdf = create_race_card(content.match, content.heats, self.t)
                    self._card = card
                self._image = page_image(self._pdf, size)
            except ImportError:
                self._image = None
                self._message = self.t("preview_missing")
            except AppError as error:
                self._image = None
                self._message = self.t(error.key, **error.params)
            except Exception as error:  # shown here, as a message box would come up again and again
                self._image = None
                self._message = self.t("error_unexpected", reason=repr(error))
            else:
                if not content.valid_date:
                    self._note = self.t("preview_bad_date")
        self._paint()

    def _paint(self) -> None:
        if self._repaint:
            self.after_cancel(self._repaint)
            self._repaint = None
        canvas = self.canvas
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if min(width, height) <= 2 * PADDING:
            return
        if self._image:
            window = (width, height)
            view = self._view or View.fitted(window)
            size = (view.width, view.height)
            box, image = view.visible(window), self._image
            if self._view:  # zoomed in: only what is in sight, drawn sharp
                image = page_part(self._pdf, size, box)
            elif image.size != size:  # stretched until it is drawn sharp after a pause
                image = image.resize(size, Image.BILINEAR)
            photo = self._photo
            if photo and (photo.width(), photo.height()) == image.size:
                photo.paste(image)  # twice as fast as a new one, which counts while zooming
            else:
                # Kept on self: Tk drops images that Python no longer refers to.
                self._photo = ImageTk.PhotoImage(image, master=self)
            left, top = round(view.left), round(view.top)
            canvas.create_rectangle(
                left - 1, top - 1, left + size[0], top + size[1], outline=style.BORDER
            )
            canvas.create_image(
                left + box[0], top + box[1], image=self._photo, anchor="nw", tags="page"
            )
        if self._message:
            canvas.create_text(
                width // 2, height // 2, text=self._message, fill=style.BLACK, font=style.FONT,
                width=width - 4 * PADDING, justify="center", tags="message",
            )
        if self._note:
            line = font.Font(self, font=style.SMALL).metrics("linespace")
            canvas.create_rectangle(0, height - line - 6, width, height, fill=style.YELLOW, width=0)
            canvas.create_text(
                width // 2, height - 3, text=self._note, fill=style.BLACK, font=style.SMALL,
                anchor="s", tags="note",
            )
