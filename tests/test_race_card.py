import unittest

from speedway.competitions import load_competitions
from speedway.i18n import Translator
from speedway.models import Heat, HeatEntry
from speedway.race_card import create_race_card, suggested_file_name

COMPETITIONS = load_competitions()
EKSTRALIGA = next(c for c in COMPETITIONS if c.id == "ekstraliga")


class RaceOrderTest(unittest.TestCase):
    def test_ekstraliga(self):
        self.assertEqual([heat.number for heat in EKSTRALIGA.heats], list(range(1, 16)))
        self.assertEqual([h.number for h in EKSTRALIGA.heats if h.nominated], [14, 15])
        for heat in EKSTRALIGA.heats:
            with self.subTest(heat=heat.number):
                helmets = {entry.helmet for entry in heat.entries}
                self.assertEqual(helmets, {"red", "blue", "yellow", "white"})
                for entry in heat.entries:
                    if entry.number is not None:
                        is_home = entry.number in EKSTRALIGA.home_numbers
                        self.assertEqual(is_home, entry.helmet in ("red", "blue"))


class RaceCardTest(unittest.TestCase):
    def assert_one_page(self, pdf):
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn(b"/Count 1", pdf)

    def test_empty_match_in_every_language(self):
        for competition in COMPETITIONS:
            for language in Translator().languages:
                with self.subTest(competition=competition.id, language=language):
                    match = competition.empty_match()
                    t = Translator(language)
                    self.assert_one_page(create_race_card(match, competition.heats, t))

    def test_other_race_orders(self):
        match = EKSTRALIGA.empty_match()
        pair = (HeatEntry("red", 9), HeatEntry("white", 1))
        for count in (1, 2, 20):
            heats = tuple(Heat(number, pair) for number in range(1, count + 1))
            with self.subTest(heats=count):
                self.assert_one_page(create_race_card(match, heats, Translator()))

    def test_file_name(self):
        match = EKSTRALIGA.empty_match()
        self.assertEqual(suggested_file_name(match), "speedway.pdf")
        match.home.name, match.away.name = "A/B", "C"
        self.assertEqual(suggested_file_name(match), "A_B - C.pdf")


if __name__ == "__main__":
    unittest.main()
