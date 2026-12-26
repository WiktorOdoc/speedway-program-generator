"""How custom formats behave, with small made-up ones instead of those in data/."""
import unittest
from dataclasses import replace

from speedway.competitions import (
    CustomIndividualCompetition, CustomTeamCompetition, Formula, IndividualOptions,
    Stage, TeamLayout,
)
from speedway.models import Heat, HeatEntry

COMMON = {"id": "test", "names": {}, "sources": {}, "is_default": False}
HEAT = Heat(1, (HeatEntry("red", 1), HeatEntry("white", 1)))
EXTRA = Heat(2, (HeatEntry("red"), HeatEntry("white")), nominated=True)
TEAM = CustomTeamCompetition(
    **COMMON, heats=(HEAT,), home_numbers=[4, 5, 6], away_numbers=[1, 2, 3],
    layouts=(
        TeamLayout({}, [4, 5, 6], [1, 2, 3], (HEAT,)),
        TeamLayout({}, [1, 2], [1, 2], (HEAT,), optional_heat=EXTRA),
    ),
)
RIDERS = tuple(HeatEntry(c, n) for n, c in enumerate(("red", "blue", "white", "yellow"), start=1))
MAIN = (Heat(1, RIDERS), Heat(2, RIDERS, total_after=True))
NOTE = {"en": "Who qualifies"}
INDIVIDUAL = CustomIndividualCompetition(
    **COMMON, heats=(), rider_count=4, main_riders=4, max_reserves=2,
    formulas=(Formula({}, MAIN, stage=1), Formula({}, MAIN, stage=2)),
    stages=(
        Stage({}, [], NOTE),
        Stage({}, [{"name": {"en": "A"}, "note": NOTE}], NOTE),
        Stage({}, [{"name": {"en": "B"}, "note": NOTE}] * 2, NOTE),
    ),
    helmets=("red", "blue"), final_names={"en": "Last"}, run_off_names={"en": "Extra"},
)._configured(IndividualOptions(stage=1))


def configured(**options):
    return INDIVIDUAL.with_options(replace(INDIVIDUAL.options, **options))


def named(match):
    for position, rider in enumerate(match.riders):
        rider.name = f"Rider {position}"
    return match


class TeamTest(unittest.TestCase):
    def test_changing_layout_keeps_riders_by_position(self):
        match = named(TEAM.empty_match())
        typed = match.rider_groups
        smaller = TEAM.with_layout(1).refit(match, typed)
        self.assertEqual(
            [[(r.number, r.name) for r in team] for team in smaller.rider_groups],
            [[(1, "Rider 0"), (2, "Rider 1")], [(1, "Rider 3"), (2, "Rider 4")]],
        )
        self.assertEqual(TEAM.refit(smaller, typed), match)

    def test_optional_heat(self):
        ticked = TEAM.with_layout(1).with_optional_heat(True)
        self.assertEqual(ticked.heats, (HEAT, EXTRA))
        self.assertEqual(ticked.with_layout(0).heats, (HEAT,))  # that layout has none
        self.assertEqual(ticked.with_layout(0).with_layout(1), ticked)
        self.assertEqual(ticked.with_optional_heat(False).heats, (HEAT,))


class IndividualTest(unittest.TestCase):
    def test_heats_after_the_main_ones(self):
        for stage, final, numbers in (
            (0, False, []), (0, True, [3]), (1, False, [3]), (2, True, [3, 4, 5])
        ):
            with self.subTest(stage=stage, final=final):
                heats = configured(stage=stage, final=final).heats
                self.assertEqual([heat.number for heat in heats if heat.nominated], numbers)
                # Otherwise there would be two totals in a row.
                self.assertEqual(heats[1].total_after, bool(numbers))

    def test_run_off_is_independent_of_the_heats(self):
        for stage, final in ((0, False), (2, True)):
            heats = configured(stage=stage, final=final, run_off=True).heats
            [run_off] = [heat for heat in heats if heat.number is None]
            self.assertEqual((run_off.names, run_off.notes), ({"en": "Extra"}, {}))
            others = tuple(heat for heat in heats if heat is not run_off)
            self.assertEqual(others, configured(stage=stage, final=final).heats)

    def test_notes_can_be_left_out(self):
        self.assertTrue(configured().heats[-1].notes)
        self.assertFalse(any(heat.notes for heat in configured(notes=False).heats))

    def test_formula_brings_its_stage_unless_another_is_picked(self):
        self.assertEqual(configured(formula=1).options.stage, 2)
        picked = configured(stage=0)
        changed = picked.with_options(replace(picked.options, formula=1))
        self.assertEqual(changed.options.stage, 0)

    def test_reserves_are_those_without_heats(self):
        self.assertEqual(INDIVIDUAL.reserves, {5, 6})
        self.assertEqual(configured(reserves=0).reserves, set())

    def test_changing_reserves_keeps_riders(self):
        match = named(INDIVIDUAL.empty_match())
        typed = match.rider_groups
        fewer = configured(reserves=0).refit(match, typed)
        self.assertEqual(len(fewer.riders), 4)
        self.assertEqual(INDIVIDUAL.refit(fewer, typed), match)


if __name__ == "__main__":
    unittest.main()
