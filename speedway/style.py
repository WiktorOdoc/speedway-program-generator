"""Looks of the app: colours, fonts and the styles of the Tk widgets."""
import ctypes
import tkinter as tk
from ctypes import wintypes
from pathlib import Path
from tkinter import font, ttk

from PIL import Image, ImageDraw, ImageTk  # Pillow is installed along with ReportLab

BLUE = "#1557C0"
BLUE_DARK = "#0E3F8F"  # a button under the mouse
BLUE_LIGHT = "#5B9BFF"  # details on black
BLACK = "#14171C"
FIELD_DARK = "#272D37"  # a drop-down list on the header
WHITE = "#FFFFFF"
PAGE = "#E9EEF5"  # behind the cards
BORDER = "#C9D2E0"
PALE_BLUE = "#E3ECFB"
MUTED = "#5B6472"
PLACEHOLDER = "#A9B4C6"  # the shield shown instead of a missing logo
# The four helmet colours.
RED, HELMET_BLUE, HELMET_WHITE, YELLOW = "#E53935", "#1E63D0", "#FFFFFF", "#FFD600"
HELMETS = (RED, HELMET_BLUE, HELMET_WHITE, YELLOW)

FONT = ("Segoe UI", 10)
BOLD = ("Segoe UI Semibold", 10)
SMALL_BOLD = ("Segoe UI Semibold", 8)
SMALL = ("Segoe UI", 9)
# Teams in the list of meetings. The city is a size up, as it looks small under
# a sponsor's name in capitals.
NAME = ("Segoe UI Semibold", 9)
CITY = ("Segoe UI Semibold", 10)
HEADING = ("Segoe UI Semibold", 12)
TITLE = ("Segoe UI", 17, "bold")


def apply_style(root: tk.Tk) -> None:
    """Widgets are on a white card unless their style says otherwise."""
    for name in ("TkDefaultFont", "TkTextFont"):
        font.nametofont(name, root=root).configure(family=FONT[0], size=FONT[1])
    root.configure(background=PAGE)

    style = ttk.Style(root)
    style.theme_use("clam")  # unlike the Windows themes, it lets colours be changed
    style.configure(".", background=WHITE, foreground=BLACK, font=FONT)

    style.configure("Page.TFrame", background=PAGE)
    style.configure(
        "Card.TFrame", relief="solid", borderwidth=1,
        bordercolor=BORDER, lightcolor=WHITE, darkcolor=WHITE,
    )
    style.configure("Field.TLabel", foreground=BLACK, font=BOLD)
    style.configure("Link.TLabel", foreground=BLUE)
    style.configure("Hint.TLabel", foreground=MUTED)
    style.configure("Status.TLabel", background=PAGE, foreground=MUTED)
    style.configure("Header.TLabel", background=BLACK, foreground=WHITE, font=BOLD)
    style.configure("Title.Header.TLabel", font=TITLE)
    style.configure("Number.TLabel", background=PALE_BLUE, foreground=BLUE_DARK, font=BOLD)

    style.configure(
        "TEntry", padding=(6, 3), fieldbackground=WHITE, bordercolor=BORDER,
        lightcolor=WHITE, darkcolor=WHITE, insertcolor=BLACK,
    )
    style.map("TEntry", bordercolor=[("focus", BLUE)], lightcolor=[("focus", BLUE)])

    style.configure(
        "Vertical.TScrollbar", background=BORDER, troughcolor=WHITE, bordercolor=WHITE,
        lightcolor=BORDER, darkcolor=BORDER, arrowcolor=MUTED, gripcount=0, arrowsize=11,
    )
    style.map("Vertical.TScrollbar", background=[("active", PLACEHOLDER)])

    _choice(style)
    _tick(style, root)
    _button(style, "Primary.TButton", BLUE, WHITE, BLUE_DARK, BLUE, (18, 5), BOLD)
    _button(style, "Big.Primary.TButton", BLUE, WHITE, BLUE_DARK, BLUE, (44, 6), HEADING)
    _button(style, "Secondary.TButton", WHITE, BLACK, PALE_BLUE, BLACK, (22, 6), HEADING)


def _button(style, name, background, foreground, hover, border, padding, text_font) -> None:
    style.configure(
        name, background=background, foreground=foreground, padding=padding,
        font=text_font, bordercolor=border, lightcolor=background,
        darkcolor=background, focuscolor=foreground, anchor="center",
    )
    states = [("disabled", BORDER), ("pressed", hover), ("active", hover)]
    style.map(
        name, background=states, lightcolor=states, darkcolor=states,
        bordercolor=[("disabled", BORDER)], foreground=[("disabled", WHITE)],
    )


def _choice(style: ttk.Style) -> None:
    """One of several buttons in a row, filled in when it is chosen."""
    name = "Choice.Toolbutton"
    style.configure(
        name, background=WHITE, foreground=BLACK, padding=(9, 2), font=FONT, anchor="center",
        relief="solid", borderwidth=1, bordercolor=BORDER, lightcolor=WHITE, darkcolor=WHITE,
    )
    filled = [("selected", BLUE), ("active", PALE_BLUE)]
    style.map(
        name, background=filled, lightcolor=filled, darkcolor=filled,
        foreground=[("selected", WHITE)], relief=[("!disabled", "solid")],
        bordercolor=[("focus", BLUE_DARK), ("selected", BLUE), ("active", BLUE)],
    )


def _tick(style: ttk.Style, root: tk.Tk) -> None:
    """A check box with a tick, as the theme's own has a cross."""
    scale, size, gap = 4, 16, 5  # drawn larger and then shrunk, for smooth edges
    images = []
    for ticked in (False, True):
        image = Image.new("RGBA", (size * scale, size * scale))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle(
            (0, 0, size * scale - 1, size * scale - 1), radius=3 * scale,
            fill=BLUE if ticked else WHITE, outline=BLUE if ticked else MUTED, width=scale,
        )
        if ticked:
            points = [(x * scale, y * scale) for x, y in ((3.5, 8.5), (6.5, 11.5), (12.5, 4.5))]
            draw.line(points, fill=WHITE, width=2 * scale, joint="curve")
        box = Image.new("RGBA", (size + gap, size))  # with space before the text
        box.paste(image.resize((size, size), Image.LANCZOS))
        images.append(ImageTk.PhotoImage(box, master=root))
    root.tick_images = images  # Tk drops images that Python no longer refers to
    style.element_create(
        "Tick.indicator", "image", images[0], ("selected", images[1]), sticky="",  # not stretched
    )
    style.layout("Tick.TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("Tick.indicator", {"side": "left"}),
        ("Checkbutton.focus", {"side": "left", "children": [
            ("Checkbutton.label", {"sticky": "nswe"}),
        ]}),
    ]})])
    style.configure("Tick.TCheckbutton", padding=(2, 2), focuscolor=BLUE)
    style.map("Tick.TCheckbutton", background=[("active", WHITE)], foreground=[("active", BLUE)])


def is_over(widget: tk.Misc, event) -> bool:
    """Whether the mouse is on the widget or on something inside it."""
    under = widget.winfo_containing(event.x_root, event.y_root)
    return bool(under) and f"{under}.".startswith(f"{widget}.")


def color_title_bar(window: int) -> None:
    """Make the title bar black, to join it with the header.

    `window` is a Windows handle. Windows 10 ignores the colours.
    """
    def colorref(color: str) -> int:  # Windows wants blue, green, red
        return int(color[5:7] + color[3:5] + color[1:3], 16)

    attributes = (
        (20, 1),  # dark mode, for light window buttons
        (35, colorref(BLACK)),  # background
        (36, colorref(WHITE)),  # text
    )
    for attribute, value in attributes:
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(window), attribute, ctypes.byref(wintypes.DWORD(value)), 4
        )


def team_logo(path: Path | None, size: int) -> Image.Image:
    """A team's logo to fit a square, or a blank shield if there is none."""
    if path:
        try:
            with Image.open(path) as image:
                logo = image.convert("RGBA")
            logo.thumbnail((size, size), Image.LANCZOS)
            return logo
        except OSError:
            pass  # the shield is shown
    return empty_shield(size)


def empty_shield(size: int) -> Image.Image:
    """The outline of a club crest, for a team without a logo."""
    scale = 4  # drawn larger and then shrunk, for smooth edges
    image = Image.new("RGBA", (64 * scale, 64 * scale))
    draw = ImageDraw.Draw(image)

    def shield(inset: int) -> list[tuple[float, float]]:
        """A flat top, straight sides and curves that meet in a point."""
        left, right, top, waist, tip = 9 + inset, 55 - inset, 4 + inset, 28, 61 - inset * 1.4
        side = [
            (
                (1 - t) ** 2 * right + 2 * (1 - t) * t * right + t**2 * 32,
                (1 - t) ** 2 * waist + 2 * (1 - t) * t * (tip - 13) + t**2 * tip,
            )
            for t in (step / 20 for step in range(21))
        ]
        mirrored = [(64 - x, y) for x, y in reversed(side)]
        return [(x * scale, y * scale) for x, y in [(left, top), (right, top), *side, *mirrored]]

    for inset, width in ((0, 3), (6, 1.5)):  # the rim and a line inside it
        outline = shield(inset)
        draw.line(outline + outline[:2], fill=PLACEHOLDER, width=round(width * scale), joint="curve")
    return image.resize((size, size), Image.LANCZOS)


def helmet_stripe(parent, height: int = 5) -> tk.Frame:
    """A band of the four helmet colours."""
    stripe = tk.Frame(parent, height=height)
    for column, color in enumerate(HELMETS):
        stripe.columnconfigure(column, weight=1, uniform="stripe")
        tk.Frame(stripe, height=height, background=color).grid(row=0, column=column, sticky="ew")
    return stripe
