"""The bar where the format of a custom match is picked, instead of a link to load."""
import tkinter as tk
from collections.abc import Callable
from dataclasses import replace
from tkinter import ttk

from .competitions import Competition, CustomIndividualCompetition, CustomTeamCompetition
from .i18n import Translator


def add_label(parent, text: str, *, first: bool = False) -> None:
    ttk.Label(parent, text=text, style="Field.TLabel").pack(
        side="left", padx=(0 if first else 22, 8)
    )


def add_choice(parent, texts: list[str], command: Callable[[int], None]) -> tk.IntVar:
    """Buttons in a row, of which one is chosen. Returns the position of that one."""
    variable = tk.IntVar(parent)
    for index, text in enumerate(texts):
        ttk.Radiobutton(
            parent, text=text, value=index, variable=variable, style="Choice.Toolbutton",
            command=lambda: command(variable.get()), cursor="hand2",
        ).pack(side="left", padx=(0, 3))
    return variable


def add_tick(parent, text: str, command: Callable[[bool], None]) -> tk.BooleanVar:
    variable = tk.BooleanVar(parent)
    ttk.Checkbutton(
        parent, text=text, variable=variable, style="Tick.TCheckbutton",
        command=lambda: command(variable.get()), cursor="hand2",
    ).pack(side="left", padx=(14, 0))
    return variable


class OptionsBar(ttk.Frame):
    def __init__(
        self, parent, competition: Competition, t: Translator,
        on_change: Callable[[Competition], None],
    ):
        super().__init__(parent, style="Card.TFrame", padding=(14, 6))
        self.competition = competition
        self.t = t
        self.on_change = on_change
        self.rows = [ttk.Frame(self), ttk.Frame(self)]
        for index, row in enumerate(self.rows):
            row.pack(fill="x", pady=(4 * index, 0))
        self._add_options()
        self.show(competition)

    def _add_options(self) -> None:
        raise NotImplementedError

    def show(self, competition: Competition) -> None:
        """Mark what is chosen in a competition, without calling `on_change`."""
        self.competition = competition


class TeamOptionsBar(OptionsBar):
    competition: CustomTeamCompetition

    def _add_options(self) -> None:
        top, bottom = self.rows
        add_label(top, self.t("layout"), first=True)
        self.layout_choice = add_choice(
            top,
            [layout.names[self.t.language] for layout in self.competition.layouts],
            lambda index: self.on_change(self.competition.with_layout(index)),
        )
        # Only the chosen layout's tick is shown.
        self.ticks: dict[int, tuple[ttk.Frame, tk.BooleanVar]] = {}
        for index, layout in enumerate(self.competition.layouts):
            if layout.optional_heat:
                holder = ttk.Frame(top)
                variable = add_tick(
                    holder, layout.optional_heat.names[self.t.language],
                    lambda ticked: self.on_change(self.competition.with_optional_heat(ticked)),
                )
                self.ticks[index] = (holder, variable)
        self.summary = ttk.Label(bottom, style="Hint.TLabel")
        self.summary.pack(side="left", pady=3)

    def show(self, competition: CustomTeamCompetition) -> None:
        super().show(competition)
        self.layout_choice.set(competition.chosen)
        for index, (holder, variable) in self.ticks.items():
            variable.set(competition.with_optional)
            if index == competition.chosen:
                holder.pack(side="left")
            else:
                holder.pack_forget()
        home, away = competition.home_numbers, competition.away_numbers
        self.summary.configure(text=self.t(
            "layout_summary",
            home=f"{home[0]}–{home[-1]}",
            away=f"{away[0]}–{away[-1]}",
            heats=len(competition.heats),
            nominated=", ".join(f"{h.number}" for h in competition.heats if h.nominated) or "–",
        ))


class IndividualOptionsBar(OptionsBar):
    competition: CustomIndividualCompetition

    def _add_options(self) -> None:
        top, bottom = self.rows
        t, competition = self.t, self.competition

        def setter(name: str) -> Callable:
            return lambda value: self._set(name, value)

        add_label(top, t("formula"), first=True)
        self.formula = add_choice(
            top, [formula.names[t.language] for formula in competition.formulas], setter("formula")
        )
        add_label(top, t("reserves"))
        self.reserves = add_choice(
            top, [f"{count}" for count in range(competition.max_reserves + 1)], setter("reserves")
        )
        add_label(top, t("column"))
        self.clubs = add_choice(
            top, [t("country"), t("club")], lambda index: self._set("clubs", bool(index))
        )

        main_heats = len(competition.formulas[0].heats)
        add_label(bottom, t("after_main", heat=main_heats), first=True)
        self.stage = add_choice(
            bottom, [stage.names[t.language] for stage in competition.stages], setter("stage")
        )
        self.run_off = add_tick(bottom, t("run_off"), setter("run_off"))
        self.final = add_tick(bottom, t("final"), setter("final"))
        self.notes = add_tick(bottom, t("qualifying_notes"), setter("notes"))

    def _set(self, name: str, value: int | bool) -> None:
        options = replace(self.competition.options, **{name: value})
        self.on_change(self.competition.with_options(options))

    def show(self, competition: CustomIndividualCompetition) -> None:
        super().show(competition)
        options = competition.options
        self.formula.set(options.formula)
        self.stage.set(options.stage)
        self.reserves.set(options.reserves)
        self.clubs.set(int(options.clubs))
        self.final.set(options.final)
        self.run_off.set(options.run_off)
        self.notes.set(options.notes)


# A new kind of custom match needs its own bar here.
OPTION_BARS = {
    CustomTeamCompetition: TeamOptionsBar,
    CustomIndividualCompetition: IndividualOptionsBar,
}
