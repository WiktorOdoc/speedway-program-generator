"""A drop-down list in the app's own style, for the dark header.

The one that comes with Tk can change its colours, but not the look of its arrow
or of the list that opens.
"""
import tkinter as tk
from collections.abc import Callable

from . import style

CHEVRON = "\ue70d"  # an arrow from the icon font that comes with Windows
CHEVRON_FONT = ("Segoe MDL2 Assets", 9)


class Dropdown(tk.Frame):
    def __init__(
        self, parent, values: list[str], index: int,
        command: Callable[[], None], width: int,
        headings: dict[int, str] | None = None,
    ):
        """`width` is in characters. `command` is called after another choice.

        `headings` gives the positions of values that start a group, and its name.
        """
        super().__init__(
            parent, background=style.FIELD_DARK, cursor="hand2", takefocus=True,
            highlightthickness=2, highlightcolor=style.BLUE_LIGHT,
            highlightbackground=style.FIELD_DARK,
        )
        self.values = values
        self.headings = headings or {}
        self.command = command
        self._index = index
        self._enabled = True
        self._popup = None

        self._text = tk.Label(
            self, text=values[index], width=width, anchor="w", font=style.HEADING,
            background=style.FIELD_DARK, foreground=style.WHITE, padx=10, pady=3,
        )
        self._text.pack(side="left", fill="x", expand=True)
        self._arrow = tk.Label(
            self, text=CHEVRON, font=CHEVRON_FONT, padx=10,
            background=style.FIELD_DARK, foreground=style.BLUE_LIGHT,
        )
        self._arrow.pack(side="right", fill="y")

        for widget in (self, self._text, self._arrow):
            widget.bind("<Button-1>", self._open)
        for key in ("<Return>", "<space>", "<Down>"):
            self.bind(key, self._open)
        self.bind("<Enter>", lambda _event: self._hover(True))
        # Tk also reports leaving when the mouse moves onto the box's own text.
        self.bind("<Leave>", lambda event: self._hover(style.is_over(self, event)))

    def current(self) -> int:
        """Position of the chosen value."""
        return self._index

    def set_current(self, index: int) -> None:
        """Show another value as chosen, without calling `command`."""
        self._index = index
        self._text.configure(text=self.values[index])

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "")
        self._text.configure(foreground=style.WHITE if enabled else style.MUTED)

    def _hover(self, over: bool) -> None:
        color = style.BLUE if over and self._enabled else style.FIELD_DARK
        self.configure(highlightbackground=color)

    def _open(self, _event=None) -> str:
        if self._enabled and not self._popup:
            self._show_list()
        return "break"

    def _show_list(self) -> None:
        popup = self._popup = tk.Toplevel(self, background=style.BORDER, padx=1, pady=1)
        popup.overrideredirect(True)  # no title bar
        popup.attributes("-topmost", True)
        rows = []
        marked = self._index

        def mark(index: int) -> None:
            """Highlight the row under the mouse or reached with the arrow keys."""
            nonlocal marked
            marked = index % len(rows)
            for number, (row, bar, label) in enumerate(rows):
                active = number == marked
                background = style.PALE_BLUE if active else style.WHITE
                row.configure(background=background)
                label.configure(background=background)
                bar.configure(background=style.BLUE if number == self._index else background)

        for index, value in enumerate(self.values):
            if index in self.headings:
                self._add_heading(popup, self.headings[index], line=index > 0)
            row = tk.Frame(popup, cursor="hand2")
            row.pack(fill="x")
            bar = tk.Frame(row, width=4)  # marks the current choice
            bar.pack(side="left", fill="y")
            label = tk.Label(
                row, text=value, anchor="w", padx=10, pady=6, foreground=style.BLACK,
                font=style.BOLD if index == self._index else style.FONT,
            )
            label.pack(side="left", fill="x", expand=True)
            rows.append((row, bar, label))
            for widget in (row, bar, label):
                widget.bind("<Enter>", lambda _event, i=index: mark(i))
                widget.bind("<ButtonRelease-1>", lambda _event, i=index: self._choose(i))
        mark(marked)

        popup.bind("<Up>", lambda _event: mark(marked - 1))
        popup.bind("<Down>", lambda _event: mark(marked + 1))
        popup.bind("<Return>", lambda _event: self._choose(marked))
        popup.bind("<space>", lambda _event: self._choose(marked))
        popup.bind("<Escape>", lambda _event: self._close())
        popup.bind("<FocusOut>", lambda _event: self._close())
        popup.bind("<ButtonPress-1>", self._press)

        popup.update_idletasks()
        width = max(self.winfo_width(), popup.winfo_reqwidth())
        x, y = self.winfo_rootx(), self.winfo_rooty() + self.winfo_height() + 2
        # Kept inside the right edge of the window.
        window = self.winfo_toplevel()
        x = min(x, window.winfo_rootx() + window.winfo_width() - width - 4)
        popup.geometry(f"{width}x{popup.winfo_reqheight()}+{x}+{y}")
        popup.focus_force()
        popup.grab_set()  # so that a click elsewhere comes here and closes the list

    @staticmethod
    def _add_heading(popup, text: str, *, line: bool) -> None:
        """The name of a group, which cannot be chosen."""
        if line:  # between this group and the one above
            tk.Frame(popup, height=1, background=style.BORDER).pack(fill="x")
        tk.Label(
            popup, text=text.upper(), anchor="w", padx=10, pady=4, font=style.SMALL_BOLD,
            background=style.WHITE, foreground=style.MUTED,
        ).pack(fill="x")

    def _press(self, event) -> None:
        popup = self._popup
        x, y = event.x_root - popup.winfo_rootx(), event.y_root - popup.winfo_rooty()
        if not (0 <= x < popup.winfo_width() and 0 <= y < popup.winfo_height()):
            self._close()

    def _close(self) -> None:
        if self._popup:
            popup, self._popup = self._popup, None
            popup.grab_release()
            popup.destroy()

    def _choose(self, index: int) -> None:
        self._close()
        if index != self._index:
            self.set_current(index)
            self.command()
