"""Rules for the editable files in data/, whatever is in them.

These do not repeat the race orders, names or numbers, so that those can be edited.
"""
import re
import unittest
from collections import Counter
from dataclasses import replace
from itertools import combinations, product

from speedway.competitions import (
    CustomIndividualCompetition, CustomTeamCompetition, IndividualCompetition,
    TeamCompetition, load_competitions,
)
from speedway.i18n import Translator
from speedway.race_card import Theme, create_race_card
from speedway.race_card.team import HOME_HELMETS

COMPETITIONS = load_competitions()
LANGUAGES = Translator().languages


def formats(competition):
    """A competition in each format that can be picked in the app."""
    if isinstance(competition, CustomTeamCompetition):
        for index, optional in product(range(len(competition.layouts)), (False, True)):
            yield competition.with_layout(index).with_optional_heat(optional)
    elif isinstance(competition, CustomIndividualCompetition):
        for formula, stage, final, run_off, reserves in product(
            range(len(competition.formulas)), range(len(competition.stages)),
            (False, True), (False, True), {0, competition.max_reserves},
        ):
            # Not with_options, which would change the stage along with the formula.
            yield competition._configured(replace(
                competition.options, formula=formula, stage=stage, final=final,
                run_off=run_off, reserves=reserves,
            ))
    else:
        yield competition


FORMATS = [format_ for competition in COMPETITIONS for format_ in formats(competition)]
TEAM = [c for c in FORMATS if isinstance(c, TeamCompetition)]
INDIVIDUAL = [c for c in FORMATS if isinstance(c, IndividualCompetition)]


class HeatTest(unittest.TestCase):
    def test_helmets_are_known_and_not_repeated_in_a_heat(self):
        known = set(Theme.load().helmets)
        for competition in FORMATS:
            for heat in competition.heats:
                with self.subTest(competition.id, heat=heat.number):
                    helmets = [entry.helmet for entry in heat.entries]
                    self.assertEqual(len(set(helmets)), len(helmets), "a helmet is repeated")
                    self.assertLessEqual(set(helmets), known)

    def test_team_heats(self):
        for competition in TEAM:
            for heat in competition.heats:
                with self.subTest(competition.id, heat=heat.number):
                    home = [e for e in heat.entries if e.helmet in HOME_HELMETS]
                    away = [e for e in heat.entries if e.helmet not in HOME_HELMETS]
                    self.assertEqual(len(home), len(away), "the teams are not equal")
                    for entries, team in (
                        (home, competition.home_numbers), (away, competition.away_numbers)
                    ):
                        numbers = [e.number for e in entries if e.number is not None]
                        self.assertEqual(len(set(numbers)), len(numbers), "a number is repeated")
                        self.assertLessEqual(set(numbers), set(team), "not in that team")

    def test_individual_heats(self):
        for competition in INDIVIDUAL:
            with self.subTest(competition.id):
                main = [
                    [entry.number for entry in heat.entries]
                    for heat in competition.heats if not heat.nominated
                ]
                rides = Counter(number for heat in main for number in heat)
                for heat in main:
                    self.assertEqual(len(set(heat)), len(heat), f"a number is repeated: {heat}")
                # A rider left out by mistake would be taken for a reserve.
                self.assertEqual(set(rides), set(range(1, len(rides) + 1)))
                self.assertLessEqual(len(rides), competition.rider_count)
                self.assertEqual(len(set(rides.values())), 1, f"unequal rides: {rides}")
                meetings = Counter(
                    pair for heat in main for pair in combinations(sorted(heat), 2)
                )
                self.assertEqual([p for p, times in meetings.items() if times > 1], [])


class CompetitionTest(unittest.TestCase):
    def test_rider_numbers_are_not_repeated_in_a_team(self):
        for competition in TEAM:
            for numbers in (competition.home_numbers, competition.away_numbers):
                self.assertEqual(len(set(numbers)), len(numbers), competition.id)

    def test_team_ones_are_first_and_custom_ones_last_of_their_kind(self):
        order = [(not isinstance(c, TeamCompetition), c.is_custom) for c in COMPETITIONS]
        self.assertEqual(order, sorted(order))

    def test_every_site_links_to_its_meetings(self):
        for competition in COMPETITIONS:
            for source in competition.sources.values():
                for language in LANGUAGES:
                    for _text, url in source.meetings_links(language):
                        self.assertTrue(url.startswith("https://") and "{" not in url)


class TextTest(unittest.TestCase):
    def test_languages_have_the_same_texts(self):
        texts = Translator().texts
        for code in texts:
            self.assertEqual(texts[code].keys(), texts["pl"].keys(), code)

    def test_names_and_notes_are_in_every_language(self):
        translated = [competition.names for competition in COMPETITIONS]
        for competition in COMPETITIONS:
            for part in ("layouts", "formulas", "stages"):
                translated += [item.names for item in getattr(competition, part, ())]
        for competition in FORMATS:
            for heat in competition.heats:
                translated += [texts for texts in (heat.names, heat.notes) if texts]
        for texts in translated:
            self.assertEqual(texts.keys(), LANGUAGES.keys(), texts)


class PageTest(unittest.TestCase):
    def test_every_format_fits_one_page_in_every_language(self):
        for language in LANGUAGES:
            t = Translator(language)
            for competition in FORMATS:
                with self.subTest(competition.id, language=language):
                    pdf = create_race_card(competition.empty_match(), competition.heats, t)
                    self.assertRegex(pdf, re.compile(rb"/Count 1\b"))


if __name__ == "__main__":
    unittest.main()
