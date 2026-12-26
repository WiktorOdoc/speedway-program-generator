"""Race card for a match between two teams.

Each half of the page has a team's score table above a column of heats. The
gap between the two team tables holds the logos, round and date. The heat
tables are wider than the team tables and reach further into that gap.
"""
from itertools import accumulate

from ..models import Heat, HeatEntry, Team, TeamMatch
from .base import PAGE_HEIGHT, PAGE_WIDTH, RaceCard

TEAM_GAP = 36  # between the team tables
HEAT_GAP = 18  # between the heat tables
LOGO_SIZE = 13.5
LOGO_SPACE = 2.5  # between a logo and its team's table
FOOTER = 5
TITLE_ROWS = 1.5  # height of the team name, in table rows
SPACE_ROWS = 0.95  # between the team table and the heats

# Column widths in mm. The column set to None takes the remaining width.
RIDES = 6  # score columns before the nominated heats
SCORE_WIDTH = 6.2
TOTAL_WIDTH = 11
HOME_HELMETS = ("red", "blue")  # tell the teams apart if both use the same numbers
HEAT_COLUMNS = {
    "heat": 11, "number": 8, "rider": None, "replacement": 38,
    "points": 9, "home": 11, "away": 11,
}


def column_positions(columns: dict, x: float, width: float) -> dict:
    """Column name -> (x, width)."""
    spare = width - sum(size for size in columns.values() if size)
    widths = [size or spare for size in columns.values()]
    starts = accumulate(widths[:-1], initial=x)
    return dict(zip(columns, zip(starts, widths)))


def team_columns(nominated: list[Heat]) -> dict:
    """Nominated heats get a column each, after a total of the rides before them."""
    columns = {"number": 7, "name": None}
    columns |= {f"ride {ride}": SCORE_WIDTH for ride in range(1, RIDES + 1)}
    if nominated:
        columns["total"] = TOTAL_WIDTH
        columns |= {f"heat {heat.number}": SCORE_WIDTH for heat in nominated}
    return columns | {"final_total": TOTAL_WIDTH, "bonus": SCORE_WIDTH}


class TeamRaceCard(RaceCard):
    match: TeamMatch

    def draw(self) -> None:
        teams = (self.match.home, self.match.away)
        self.names = [{rider.number: rider.name for rider in team.riders} for team in teams]
        self.team_width = (PAGE_WIDTH - 2 * self.margin - TEAM_GAP) / 2
        self.heat_width = (PAGE_WIDTH - 2 * self.margin - HEAT_GAP) / 2
        left = self.margin
        right_team = PAGE_WIDTH - self.margin - self.team_width
        right = PAGE_WIDTH - self.margin - self.heat_width

        scheduled = [heat for heat in self.heats if not heat.nominated]
        nominated = [heat for heat in self.heats if heat.nominated]
        self.team_columns = team_columns(nominated)
        split = (len(self.heats) + 1) // 2
        columns = [scheduled[:split], scheduled[split:]]

        # Row height is set by the taller half, so any race order fits the page.
        team_rows = TITLE_ROWS + 2 + max(len(team.riders) for team in teams) + SPACE_ROWS
        left_rows = self._heat_rows(columns[0])
        right_rows = self._heat_rows(columns[1])
        self.continued = False  # whether the nominated heats are in the table of the others
        if nominated:
            right_rows += TITLE_ROWS + self._heat_rows(nominated)
            if right_rows > left_rows:  # no room for a table of their own, e.g. with a Superheat
                self.continued = True
                columns[1] = columns[1] + nominated
                right_rows = self._heat_rows(columns[1])
        available = PAGE_HEIGHT - 2 * self.margin - FOOTER
        self.row = available / (team_rows + max(left_rows, right_rows))

        top = self.margin
        self._draw_team(left, top, self.match.home, self.t("home"))
        self._draw_team(right_team, top, self.match.away, self.t("away"))
        self._draw_centre(left + self.team_width, top, (team_rows - SPACE_ROWS) * self.row)

        heats_top = top + team_rows * self.row
        self._draw_heats(left, heats_top, columns[0])
        self._draw_heats(right, heats_top, columns[1])
        if nominated and not self.continued:
            # Lined up with the bottom of the page rather than the heats above.
            bottom = heats_top + max(left_rows, right_rows) * self.row
            y = bottom - self._heat_rows(nominated) * self.row
            self.text(
                right, y - TITLE_ROWS * self.row, self.heat_width, TITLE_ROWS * self.row,
                self.t("card_nominated" if len(nominated) > 1 else "card_nominated_one"),
                size=10, bold=True, align="center",
            )
            self._draw_heats(right, y, nominated)

        self.text(
            left, PAGE_HEIGHT - self.margin - FOOTER + 1, self.heat_width, FOOTER - 1,
            self.match.stadium, size=7.5,
        )

    @staticmethod
    def _heat_rows(heats: list[Heat]) -> int:
        """Table rows needed, including the heading."""
        return 1 + sum(len(heat.entries) for heat in heats) if heats else 0

    def _draw_heading(self, y: float, columns: dict, labels: dict) -> None:
        for name, (x, width) in columns.items():
            self.fill(x, y, width, self.row, self.theme.colors["header"])
            self.text(x, y, width, self.row, labels[name], size=7, bold=True, align="center")

    def _draw_team(self, x: float, y: float, team: Team, side: str) -> None:
        row, top = self.row, y
        columns = column_positions(self.team_columns, x, self.team_width)
        self.text(
            x, y, self.team_width, TITLE_ROWS * row, team.name, size=13, bold=True, align="center"
        )
        y += TITLE_ROWS * row
        table_top = y
        total = self.t("card_total")
        labels = {name: name.split()[-1] for name in columns} | {
            "number": self.t("card_number"), "name": side,
            "total": total, "final_total": total, "bonus": self.t("card_bonus"),
        }
        self._draw_heading(y, columns, labels)
        y += row

        for name in {"number", "total", "final_total"} & columns.keys():
            column_x, width = columns[name]
            self.fill(
                column_x, y, width, len(team.riders) * row, self.theme.colors["total"]
            )
        for rider in team.riders:
            self.line(x, y, x + self.team_width, y)
            self.text(*self._cell(columns, "number", y), f"{rider.number}", align="center")
            self.text(*self._cell(columns, "name", y), rider.name, size=8.5, bold=True)
            y += row
        for column_x, _ in list(columns.values())[1:]:
            self.line(column_x, table_top, column_x, y)

        # Last row: coach and manager, and the team's total under the final totals.
        total_x, total_width = columns["final_total"]
        staff = [
            f" {self.t(key)}: {name}"
            for key, name in (("coach", team.coach), ("manager", team.manager))
            if name
        ]
        # With both, the line between them continues the one before the third ride.
        edges = [x, total_x]
        if len(staff) == 2:
            edges.insert(1, columns["ride 3"][0])
            self.line(edges[1], y, edges[1], y + row)
        for text, left, right in zip(staff, edges, edges[1:]):
            self.text(left, y, right - left, row, text, size=8)
        self.fill(total_x, y, total_width, row, self.theme.colors["total"])
        for line_x in (total_x, total_x + total_width):
            self.line(line_x, y, line_x, y + row)
        self.line(x, y, x + self.team_width, y, strong=True)
        self.line(x, table_top, x + self.team_width, table_top, strong=True)
        self.box(x, top, self.team_width, y + row - top)

    def _draw_centre(self, x: float, y: float, height: float) -> None:
        match = self.match
        lines = [
            (match.league, 8),
            (match.round and f"{self.t('round')} {match.round}", 9),
            (match.date and match.date.strftime("%d.%m.%Y"), 10),
            (match.has_time and match.date.strftime("%H:%M"), 10),
        ]
        line_height = 4.6
        logos = [
            (self.match.home.logo, x + LOGO_SPACE),
            (self.match.away.logo, x + TEAM_GAP - LOGO_SPACE - LOGO_SIZE),
        ]
        text_height = len(lines) * line_height
        logo_height = LOGO_SIZE + 4 if self.theme.page["show_logos"] else 0
        y += (height - logo_height - text_height) / 2
        if self.theme.page["show_logos"]:
            opacity = self.theme.page["logo_opacity"]
            for logo, logo_x in logos:
                if logo and logo.exists():
                    self.image(logo, logo_x, y, LOGO_SIZE, LOGO_SIZE, opacity=opacity)
        for index, (text, size) in enumerate(lines):
            self.text(
                x, y + logo_height + index * line_height, TEAM_GAP, line_height,
                text, size=size, bold=True, align="center",
            )

    def _draw_heats(self, x: float, y: float, heats: list[Heat]) -> None:
        if not heats:
            return
        top = y
        columns = column_positions(HEAT_COLUMNS, x, self.heat_width)
        self._draw_heading(y, columns, {name: self.t(f"card_{name}") for name in columns})
        y += self.row
        for heat in heats:
            self._draw_heat(y, columns, heat)
            self.line(x, y, x + self.heat_width, y, strong=True)
            y += len(heat.entries) * self.row
        for column_x, _ in list(columns.values())[1:]:
            self.line(column_x, top, column_x, y)
        self.box(x, top, self.heat_width, y - top)

    def _draw_heat(self, y: float, columns: dict, heat: Heat) -> None:
        height = len(heat.entries) * self.row
        heat_x, heat_width = columns["heat"]
        self.text(
            heat_x, y, heat_width, height, f"{heat.number}", size=13, align="center"
        )
        label = heat.names.get(self.t.language)  # e.g. the Superheat
        if not label and heat.nominated and self.continued:
            label = self.t("card_nominated_short")
        if label:  # below the number
            self.text(
                heat_x + 0.4, y + height - self.row, heat_width - 0.8, self.row, label,
                size=6, align="center",
            )

        number_x, number_width = columns["number"]
        row_x = columns["rider"][0]
        row_end = columns["home"][0]
        for index, entry in enumerate(heat.entries):
            row_y = y + index * self.row
            colors = self.theme.helmets[entry.helmet]
            self.fill(number_x, row_y, number_width, self.row, colors["number"])
            self.fill(row_x, row_y, row_end - row_x, self.row, colors["row"])
            if index:
                self.line(number_x, row_y, row_end, row_y)
            if entry.number is not None:
                self.text(
                    *self._cell(columns, "number", row_y), f"{entry.number}",
                    size=8.5, bold=True, align="center",
                )
                self.text(
                    *self._cell(columns, "rider", row_y), self._name(entry), size=8.5
                )

        # Score boxes: this heat's score above, the running match score below.
        for name in ("home", "away"):
            score_x, width = columns[name]
            middle = y + height / 2
            self.fill(score_x, middle, width, height / 2, self.theme.colors["total"])
            self.line(score_x, middle, score_x + width, middle)

    def _name(self, entry: HeatEntry) -> str:
        home, away = self.names
        if entry.number in home and entry.number in away:
            return (home if entry.helmet in HOME_HELMETS else away)[entry.number]
        return (home if entry.number in home else away)[entry.number]

    def _cell(self, columns: dict, name: str, y: float) -> tuple:
        x, width = columns[name]
        return x, y, width, self.row
