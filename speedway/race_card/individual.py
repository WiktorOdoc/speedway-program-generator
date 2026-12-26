"""Race card for an individual meeting.

One large table has a row for each rider and a column for each heat. A box is
coloured where the rider takes part, in the colour of their helmet. The last
heats, whose riders are not known in advance, are below the table.
"""
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics

from ..models import Heat, IndividualMatch
from .base import CELL_PADDING, PAGE_HEIGHT, PAGE_WIDTH, RaceCard

TITLE_HEIGHT = 8
LOGO_WIDTH = 34  # at most; a logo keeps its shape
DETAILS_HEIGHT = 6
HEADING_HEIGHT = 6
TABLE_SPACE = 6  # at least, between the table and the last heats
FINAL_ROW = 5.8
FINAL_WIDTH = 68
NOTE_HEIGHT = 5
FINAL_GAP = 10  # between the last heats

# Column widths in mm. The heats share what is left.
RIDER_COLUMNS = {"number": 7, "name": 42, "racing_number": 8, "country": 8.5}
TOTAL_WIDTH = 9.5  # wider than the heats, for two digits
PLACE_WIDTH = 9
CLUB_WIDTH = 22  # at most, for clubs that are not just codes


class IndividualRaceCard(RaceCard):
    match: IndividualMatch

    def draw(self) -> None:
        self.left = self.margin
        self.width = PAGE_WIDTH - 2 * self.margin
        finals = [heat for heat in self.heats if heat.nominated]
        final_rows = max((len(heat.entries) for heat in finals), default=0)

        self._draw_title(self.margin)
        top = self.margin + TITLE_HEIGHT + DETAILS_HEIGHT
        bottom = PAGE_HEIGHT - self.margin
        if finals:
            bottom -= (1 + final_rows) * FINAL_ROW + NOTE_HEIGHT
            self._draw_finals(bottom, finals)
            bottom -= TABLE_SPACE
        self._draw_table(top, bottom)

    def _helmet_color(self, helmet: str) -> str:
        if helmet == "white":
            return self.theme.individual["white_helmet"]
        return self.theme.helmets[helmet]["number"]

    def _draw_title(self, y: float) -> None:
        match = self.match
        page = self.theme.page
        if page["show_logos"] and match.logo and match.logo.exists():
            self.image(
                match.logo, self.left, y, LOGO_WIDTH, TITLE_HEIGHT,
                opacity=page["logo_opacity"], anchor="w",
            )
        self.text(
            self.left, y, self.width, TITLE_HEIGHT, match.name,
            size=15, bold=True, align="center",
        )
        details = (
            match.round and f"{self.t('round')} {match.round}",
            match.stadium,
            match.date and match.date.strftime(
                "%d.%m.%Y %H:%M" if match.has_time else "%d.%m.%Y"
            ),
        )
        self.text(
            self.left, y + TITLE_HEIGHT - 1, self.width, DETAILS_HEIGHT,
            "   |   ".join(filter(None, details)), size=9.5, align="center",
        )

    def _columns(self) -> list[tuple[str, str, float, float]]:
        """Kind, heading, x and width of each table column."""
        t = self.t
        numbered = [heat for heat in self.heats if heat.number is not None]
        totals = sum(heat.total_after for heat in numbered) + 1
        widths = self._rider_widths()
        spare = self.width - sum(widths.values()) - PLACE_WIDTH
        heat_width = (spare - totals * TOTAL_WIDTH) / len(numbered)

        headings = {
            "number": t("card_position"), "name": t("card_rider"),
            "racing_number": t("card_racing_number"), "country": t("card_club" if self.match.shows_clubs else "card_country"),
        }
        parts = [(kind, headings[kind], size) for kind, size in widths.items()]
        for heat in numbered:
            parts.append(("heat", f"{heat.number}", heat_width))
            if heat.total_after:
                parts.append(("total", t("card_total"), TOTAL_WIDTH))
        parts.append(("total", t("card_total"), TOTAL_WIDTH))
        parts.append(("place", t("card_place"), PLACE_WIDTH))

        columns, x = [], self.left
        for kind, heading, width in parts:
            columns.append((kind, heading, x, width))
            x += width
        return columns

    def _rider_widths(self) -> dict[str, float]:
        """The club column is wider if a full name has been typed in it."""
        clubs = [rider.country for rider in self.match.entrants if len(rider.country) > 4]
        if not (self.match.shows_clubs and clubs):
            return RIDER_COLUMNS
        font = self.theme.fonts["regular"]
        longest = max(pdfmetrics.stringWidth(club, font, 8) for club in clubs) / mm
        width = max(RIDER_COLUMNS["country"], min(CLUB_WIDTH, longest + 2 * CELL_PADDING))
        return RIDER_COLUMNS | {"country": width}

    def _draw_table(self, top: float, bottom: float) -> None:
        riders = self.match.entrants
        columns = self._columns()
        colors = self.theme.colors
        first_row = top + HEADING_HEIGHT
        # Square heat boxes, or a little lower if the page is full.
        heat_width = next(width for kind, _, _, width in columns if kind == "heat")
        row = min((bottom - first_row) / len(riders), heat_width)
        bottom = first_row + len(riders) * row
        right = self.left + self.width
        helmets = {
            (entry.number, f"{heat.number}"): entry.helmet
            for heat in self.heats
            for entry in heat.entries
            if entry.number is not None
        }

        # All colours first, so that they do not cover any lines.
        for kind, heading, x, width in columns:
            self.fill(x, top, width, HEADING_HEIGHT, colors["header"])
            self.text(x, top, width, HEADING_HEIGHT, heading, size=7.5, bold=True, align="center")
            if kind in ("number", "total"):
                self.fill(x, first_row, width, bottom - first_row, colors["total"])
            elif kind == "heat":
                self.fill(
                    x, first_row, width, bottom - first_row, self.theme.individual["background"]
                )
                for index, rider in enumerate(riders):
                    helmet = helmets.get((rider.number, heading))
                    if helmet:
                        self.fill(
                            x, first_row + index * row, width, row, self._helmet_color(helmet)
                        )

        riding = {number for number, _ in helmets}
        for index, rider in enumerate(riders):
            y = first_row + index * row
            values = {
                "number": f"{rider.number}", "name": rider.name,
                "racing_number": rider.racing_number, "country": rider.country,
            }
            for kind, _, x, width in columns[: len(RIDER_COLUMNS)]:
                is_name = kind == "name"
                self.text(
                    x, y, width, row, values[kind],
                    size=9.5 if is_name else 8.5, bold=is_name,
                    align="left" if is_name else "center",
                )
            self.line(self.left, y, right, y)
        for kind, _, x, width in columns:
            self.line(x, top, x, bottom)
        for kind, _, x, width in columns:
            if kind == "total":
                self.line(x, top, x, bottom, strong=True)
                self.line(x + width, top, x + width, bottom, strong=True)
        for index, rider in enumerate(riders):
            # The reserves, who have no heats of their own, are set apart.
            if index and rider.number not in riding and riders[index - 1].number in riding:
                y = first_row + index * row
                self.line(self.left, y, right, y, strong=True)
        for kind, heading, x, width in columns:
            for index, rider in enumerate(riders):
                if kind == "heat" and (rider.number, heading) in helmets:
                    self.outline(x, first_row + index * row, width, row)
        heats_x = next(x for kind, _, x, _ in columns if kind == "heat")
        self.line(heats_x, top, heats_x, bottom, strong=True)
        self.line(self.left, first_row, right, first_row, strong=True)
        self.box(self.left, top, self.width, bottom - top)

    def _draw_finals(self, top: float, finals: list[Heat]) -> None:
        fitting = (self.width - (len(finals) - 1) * FINAL_GAP) / len(finals)
        width = min(FINAL_WIDTH, fitting)
        used = len(finals) * width + (len(finals) - 1) * FINAL_GAP
        x = self.left + (self.width - used) / 2
        for heat in finals:
            self._draw_final(x, top, width, heat)
            x += width + FINAL_GAP

    def _draw_final(self, x: float, top: float, width: float, heat: Heat) -> None:
        language = self.t.language
        number_width, points_width = 9, 12
        points_x = x + width - points_width
        title = heat.names.get(language, "")
        if heat.number is not None:
            title += f" ({self.t('card_heat')} {heat.number})"
        self.fill(x, top, width, FINAL_ROW, self.theme.colors["header"])
        self.text(x, top, width - points_width, FINAL_ROW, title, size=9, bold=True, align="center")
        self.text(
            points_x, top, points_width, FINAL_ROW, self.t("card_points"),
            size=8, bold=True, align="center",
        )
        y = top + FINAL_ROW
        for entry in heat.entries:
            self.fill(x, y, number_width, FINAL_ROW, self._helmet_color(entry.helmet))
            self.fill(
                x + number_width, y, width - number_width, FINAL_ROW,
                self.theme.helmets[entry.helmet]["row"],
            )
            self.line(x, y, x + width, y)
            y += FINAL_ROW
        self.line(x + number_width, top + FINAL_ROW, x + number_width, y)
        self.line(points_x, top, points_x, y)
        for index in range(len(heat.entries)):
            self.outline(x, top + (index + 1) * FINAL_ROW, number_width, FINAL_ROW)
        self.box(x, top, width, y - top)
        self.text(
            x, y + 0.5, width, NOTE_HEIGHT - 0.5, heat.notes.get(language, ""),
            size=7.5, align="center",
        )
