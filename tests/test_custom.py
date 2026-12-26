import re
import unittest
from collections import Counter, defaultdict
from dataclasses import replace
from itertools import product
from unittest import mock

from speedway.competitions import load_competitions
from speedway.i18n import Translator
from speedway.models import HeatEntry
from speedway.race_card import Theme, create_race_card
from speedway.race_card.individual import IndividualRaceCard
from speedway.race_card.team import TeamRaceCard, team_columns

COMPETITIONS = {c.id: c for c in load_competitions()}
TEAM, INDIVIDUAL = COMPETITIONS["custom_team"], COMPETITIONS["custom_individual"]
POLISH, SWEDISH, BRITISH = (TEAM.with_layout(index) for index in range(3))
SUPERHEAT = BRITISH.with_optional_heat(True)


def side(entry: HeatEntry) -> str:
    return "home" if entry.helmet in ("red", "blue") else "away"


def named(match):
    for group, riders in enumerate(match.rider_groups):
        for position, rider in enumerate(riders):
            rider.name = f"{group}-{position}"
    return match


class ListTest(unittest.TestCase):
    def test_last_of_their_kind(self):
        self.assertEqual(
            list(COMPETITIONS),
            ["ekstraliga", "custom_team", "imp", "sec", "sgp", "custom_individual"],
        )
        self.assertFalse(TEAM.sources or INDIVIDUAL.sources)


class TeamLayoutTest(unittest.TestCase):
    def test_polish_is_the_ekstraliga_one(self):
        self.assertEqual(POLISH.heats, COMPETITIONS["ekstraliga"].heats)

    def test_swedish(self):
        self.assertEqual(SWEDISH.home_numbers, list(range(1, 8)))
        self.assertEqual(SWEDISH.away_numbers, list(range(1, 8)))
        self.assertEqual([h.number for h in SWEDISH.heats if h.nominated], [15])
        columns = team_columns([h for h in SWEDISH.heats if h.nominated])
        self.assertEqual([name for name in columns if name.startswith("heat")], ["heat 15"])
        gates = defaultdict(list)
        for heat in SWEDISH.heats:
            self.assertEqual(len({entry.helmet for entry in heat.entries}), 4)
            self.assertEqual(Counter(map(side, heat.entries)), {"home": 2, "away": 2})
            for gate, entry in zip("ABCD", heat.entries):
                if entry.number:
                    gates[side(entry), entry.number].append(gate)
        self.assertEqual(len(gates), 14)
        for rider, used in gates.items():
            self.assertEqual(sorted(used), list("ABCD"), rider)

    def test_british(self):
        self.assertEqual(BRITISH.home_numbers, list(range(1, 9)))
        self.assertEqual(BRITISH.away_numbers, list(range(1, 9)))
        self.assertEqual([h.number for h in BRITISH.heats if h.nominated], [15])
        gates = defaultdict(list)
        for heat in BRITISH.heats[:14]:
            self.assertEqual(Counter(map(side, heat.entries)), {"home": 2, "away": 2})
            self.assertEqual(len({entry.helmet for entry in heat.entries}), 4)
            numbers = {entry.helmet: entry.number for entry in heat.entries}
            # The lower number of a pair is in red or white.
            self.assertLess(numbers["red"], numbers["blue"])
            self.assertLess(numbers["white"], numbers["yellow"])
            for gate, entry in zip("ABCD", heat.entries):
                gates[side(entry), entry.number].append(gate)
        self.assertEqual(len(gates), 14)  # not number 8
        for rider, used in gates.items():
            self.assertEqual(sorted(used), list("ABCD"), rider)

    def test_british_rows_are_by_gate_rather_than_colour(self):
        first = [(entry.number, entry.helmet) for entry in BRITISH.heats[0].entries]
        self.assertEqual(first, [(2, "yellow"), (2, "blue"), (1, "white"), (1, "red")])

    def test_superheat(self):
        self.assertEqual(len(BRITISH.heats), 15)
        last = SUPERHEAT.heats[-1]
        self.assertEqual((last.number, last.nominated, last.names["en"]), (16, True, "Superheat"))
        self.assertEqual(SUPERHEAT.heats[:-1], BRITISH.heats)
        columns = team_columns([h for h in SUPERHEAT.heats if h.nominated])
        self.assertEqual([c for c in columns if c.startswith("heat")], ["heat 15", "heat 16"])
        # Only the British layout has it, and it stays ticked on the way back.
        self.assertEqual(SUPERHEAT.with_layout(1).heats, SWEDISH.heats)
        self.assertEqual(SUPERHEAT.with_layout(1).with_layout(2), SUPERHEAT)
        self.assertEqual(SUPERHEAT.with_optional_heat(False), BRITISH)

    def test_superheat_joins_the_table_so_that_both_halves_are_level(self):
        for layout, joined in ((POLISH, False), (SWEDISH, False), (BRITISH, False), (SUPERHEAT, True)):
            card = TeamRaceCard(layout.empty_match(), layout.heats, Translator(), Theme.load())
            card.render()
            self.assertEqual(card.continued, joined)

    def test_same_numbers_in_both_teams(self):
        for layout in (SWEDISH, BRITISH, SUPERHEAT):
            match = named(layout.empty_match())
            card = TeamRaceCard(match, layout.heats, Translator(), Theme.load())
            with mock.patch.object(card, "text") as text:
                card.render()
            drawn = Counter(call.args[4] for call in text.call_args_list)
            for rider in match.riders:  # once in the table and in four heats, except number 8
                self.assertEqual(drawn[rider.name], 1 if rider.number == 8 else 5, rider.name)

    def test_changing_layout_keeps_riders_by_position(self):
        match = named(POLISH.empty_match())
        typed = match.rider_groups
        smaller = SWEDISH.refit(match, typed)
        self.assertEqual([r.number for r in smaller.away.riders], list(range(1, 8)))
        self.assertEqual([r.name for r in smaller.home.riders], [f"0-{n}" for n in range(7)])
        self.assertEqual(POLISH.refit(smaller, typed), match)


class IndividualFormatTest(unittest.TestCase):
    def configured(self, **options):
        return INDIVIDUAL.with_options(replace(INDIVIDUAL.options, **options))

    def test_presets_are_the_real_competitions(self):
        for formula, known in enumerate(("sgp", "sec")):
            self.assertEqual(self.configured(formula=formula).heats, COMPETITIONS[known].heats)

    def test_a_picked_stage_outlives_a_change_of_formula(self):
        picked = self.configured(stage=2)
        changed = picked.with_options(replace(picked.options, formula=1))
        self.assertEqual(changed.options.stage, 2)

    def test_stages(self):
        names = [stage.names["en"] for stage in INDIVIDUAL.stages]
        self.assertEqual(names, ["None", "1 semi-final", "2 semi-finals", "2 LCQs"])

    def test_run_off_is_independent_of_the_heats(self):
        for stage, final in product(range(len(INDIVIDUAL.stages)), (False, True)):
            without = self.configured(stage=stage, final=final).heats
            heats = self.configured(stage=stage, final=final, run_off=True).heats
            [run_off] = [heat for heat in heats if heat.number is None]
            self.assertEqual((run_off.names["en"], run_off.notes), ("Run-off", {}))
            self.assertEqual(tuple(heat for heat in heats if heat is not run_off), without)

    def test_run_off_has_no_number_or_column(self):
        def columns_and_texts(competition):
            match = competition.empty_match()
            card = IndividualRaceCard(match, competition.heats, Translator("en"), Theme.load())
            with mock.patch.object(card, "text") as text:
                card.render()
            return card._columns(), [call.args[4] for call in text.call_args_list]

        for stage, final in product(range(len(INDIVIDUAL.stages)), (False, True)):
            columns, _ = columns_and_texts(self.configured(stage=stage, final=final))
            ticked, texts = columns_and_texts(
                self.configured(stage=stage, final=final, run_off=True)
            )
            self.assertEqual(ticked, columns)
            self.assertIn("Run-off", texts)
            self.assertNotIn("None", [text for text in texts if text])

    def test_every_combination_fits_one_page(self):
        t = Translator()
        base = INDIVIDUAL.options
        for formula, stage, final, run_off, notes, reserves, clubs in product(
            range(2), range(len(INDIVIDUAL.stages)), *[(False, True)] * 3, range(3), (False, True)
        ):
            options = replace(
                base, formula=formula, stage=stage, final=final, run_off=run_off,
                notes=notes, reserves=reserves, clubs=clubs,
            )
            with self.subTest(options=options):
                competition = INDIVIDUAL._configured(options)
                last = [heat for heat in competition.heats if heat.nominated]
                expected = len(INDIVIDUAL.stages[stage].heats) + final
                self.assertEqual(len(last), expected + run_off)
                self.assertEqual(
                    [h.number for h in competition.heats if h.number],
                    list(range(1, 21 + expected)),
                )
                self.assertEqual(competition.heats[19].total_after, bool(expected))
                self.assertEqual(len(competition.reserves), reserves)
                if not notes:
                    self.assertFalse(any(heat.notes for heat in last))
                pdf = create_race_card(competition.empty_match(), competition.heats, t)
                self.assertTrue(re.search(rb"/Count 1\b", pdf))

    def test_changing_reserves_keeps_riders(self):
        match = named(INDIVIDUAL.empty_match())
        typed = match.rider_groups
        fewer = self.configured(reserves=0).refit(match, typed)
        self.assertEqual(len(fewer.riders), 16)
        self.assertEqual(INDIVIDUAL.refit(fewer, typed), match)


if __name__ == "__main__":
    unittest.main()
