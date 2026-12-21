"""What all race cards share: the theme, the page and drawing of table cells.

Positions are in millimetres from the top left corner of the page.
"""
import os
import tomllib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .. import DATA_DIR
from ..i18n import Translator
from ..models import Heat, Match

FONT_DIR = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
PAGE_WIDTH, PAGE_HEIGHT = (size / mm for size in landscape(A4))
CELL_PADDING = 1.2
THIN, MEDIUM, THICK = 0.4, 0.7, 0.9  # line widths in points


@dataclass(frozen=True)
class Theme:
    """Settings from data/theme.toml."""

    helmets: dict[str, dict[str, str]]
    individual: dict[str, str]
    colors: dict[str, str]
    page: dict
    fonts: dict[str, str]

    @classmethod
    def load(cls) -> "Theme":
        text = (DATA_DIR / "theme.toml").read_text(encoding="utf-8-sig")
        return cls(**tomllib.loads(text))


class RaceCard(ABC):
    def __init__(self, match: Match, heats: tuple[Heat, ...], t: Translator, theme: Theme):
        self.match = match
        self.heats = heats
        self.t = t
        self.theme = theme
        self.margin = theme.page["margin_mm"]
        self._buffer = BytesIO()
        self.canvas = Canvas(self._buffer, pagesize=landscape(A4))
        self.canvas.setTitle(match.title)
        for file_name in theme.fonts.values():
            # Named after the file, so that a changed theme is not ignored.
            pdfmetrics.registerFont(TTFont(file_name, FONT_DIR / file_name))

    def render(self) -> bytes:
        self.draw()
        self.canvas.save()
        return self._buffer.getvalue()

    @abstractmethod
    def draw(self) -> None:
        """Draw the whole page."""

    def text(
        self, x, y, width, height, text, *, size=8.0, bold=False, align="left"
    ) -> None:
        """Vertically centred text, made smaller if it is too wide."""
        if not text:
            return
        font = self.theme.fonts["bold" if bold else "regular"]
        room = (width - 2 * CELL_PADDING) * mm if align == "left" else (width - 0.6) * mm
        size = min(size, size * room / pdfmetrics.stringWidth(text, font, size))
        self.canvas.setFillColor(HexColor(self.theme.colors["text"]))
        self.canvas.setFont(font, size)
        # Capital letters are about 0.72 of the font size tall.
        baseline = (PAGE_HEIGHT - y - height / 2) * mm - 0.36 * size
        if align == "left":
            self.canvas.drawString((x + CELL_PADDING) * mm, baseline, text)
        else:
            self.canvas.drawCentredString((x + width / 2) * mm, baseline, text)

    def fill(self, x, y, width, height, color: str) -> None:
        if color.upper() == "#FFFFFF":
            return
        self.canvas.setFillColor(HexColor(color))
        self.canvas.rect(
            x * mm, (PAGE_HEIGHT - y - height) * mm, width * mm, height * mm,
            stroke=0, fill=1,
        )

    def line(self, x1, y1, x2, y2, *, strong=False) -> None:
        self.canvas.setStrokeColor(
            HexColor(self.theme.colors["strong_line" if strong else "line"])
        )
        self.canvas.setLineWidth(THICK if strong else THIN)
        self.canvas.setLineCap(2 if strong else 0)  # 2 closes the corners of boxes
        self.canvas.line(
            x1 * mm, (PAGE_HEIGHT - y1) * mm, x2 * mm, (PAGE_HEIGHT - y2) * mm
        )

    def box(self, x, y, width, height) -> None:
        """A strong border."""
        self.line(x, y, x + width, y, strong=True)
        self.line(x, y + height, x + width, y + height, strong=True)
        self.line(x, y, x, y + height, strong=True)
        self.line(x + width, y, x + width, y + height, strong=True)

    def outline(self, x, y, width, height) -> None:
        """A dark border that is thinner than that of a whole table."""
        self.canvas.setStrokeColor(HexColor(self.theme.colors["strong_line"]))
        self.canvas.setLineWidth(MEDIUM)
        self.canvas.rect(
            x * mm, (PAGE_HEIGHT - y - height) * mm, width * mm, height * mm,
            stroke=1, fill=0,
        )

    def image(self, path: Path, x, y, width, height, *, opacity=1.0, anchor="c") -> None:
        self.canvas.saveState()  # so that the opacity applies to this image only
        self.canvas.setFillAlpha(opacity)
        self.canvas.drawImage(
            str(path), x * mm, (PAGE_HEIGHT - y - height) * mm, width * mm, height * mm,
            mask="auto", preserveAspectRatio=True, anchor=anchor,
        )
        self.canvas.restoreState()
