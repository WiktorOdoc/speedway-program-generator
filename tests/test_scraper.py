import json
import unittest
from datetime import datetime

from speedway.competitions import load_competitions
from speedway.errors import AppError
from speedway.i18n import Translator
from speedway.name_swaps import parse_swaps
from speedway.scrapers import scraper_for
from speedway.scrapers.ekstraliga import EkstraligaScraper, city_of
from speedway.timezone import central_european_time

EKSTRALIGA = next(c for c in load_competitions() if c.id == "ekstraliga")


def page(code="PGEE", **changes):
    """A page with the same embedded data structure as ekstraliga.pl."""
    match = {
        "season": 2026,
        "match_type_id": 1,
        "datetime_schedule": 1788706800000,
        "round": 15,
        "match_type": {"shortname": {"pl": code}, "name": {"pl": code}},
        "track": {"city": "Leszno", "fullname": "Stadion im. Alfreda Smoczyka"},
        "card_teams": [
            {"no": 2, "team_id": 3, "team_title": "Sparta", "coach": None, "manager": "Jakub Król"},
            {"no": 1, "team_id": 6, "team_title": "Unia", "coach": "Rafał Okoniewski", "manager": None},
        ],
    }
    lineups = [
        {"no": 1, "rider": {"name": "Daniel", "surname": "Bewley"}},
        {"no": 10, "rider": {"name": "Janusz", "surname": "Kołodziej"}},
        {"no": 16, "rider": None},
    ]
    data = {"match": match, "lineups": lineups} | changes
    text = '1:["$",{"data":' + json.dumps(data, separators=(",", ":")) + "}]"
    middle = len(text) // 2  # the real site also splits its data across scripts
    return "".join(
        f"<script>self.__next_f.push([1,{json.dumps(part)}])</script>"
        for part in (text[:middle], text[middle:])
    )


class ParseTest(unittest.TestCase):
    def parse(self, html):
        return EkstraligaScraper().parse(html, EKSTRALIGA)

    def test_full_match(self):
        match, logo_urls = self.parse(page())
        self.assertEqual(match.date, datetime(2026, 9, 6, 17, 0))
        self.assertEqual(match.stadium, "Stadion im. Alfreda Smoczyka, Leszno")
        self.assertEqual((match.home.name, match.away.name), ("Unia", "Sparta"))
        self.assertEqual((match.home.coach, match.home.manager), ("Rafał Okoniewski", ""))
        self.assertEqual((match.away.coach, match.away.manager), ("", "Jakub Król"))
        self.assertEqual([r.number for r in match.home.riders], list(range(9, 17)))
        self.assertEqual(match.home.riders[1].name, "Janusz Kołodziej")
        self.assertEqual(match.home.riders[7].name, "")
        self.assertEqual(match.away.riders[0].name, "Daniel Bewley")
        self.assertEqual(
            [[url.rsplit("/", 1)[1] for url in urls] for urls in logo_urls],
            [
                ["6_2026_1_128x128.png", "6_2026_128x128.png"],
                ["3_2026_1_128x128.png", "3_2026_128x128.png"],
            ],
        )

    def test_second_league(self):
        match, _ = self.parse(page(code="M2E"))
        self.assertEqual(match.home.name, "Unia")
        self.assertEqual(match.league, "Metalkas 2. Ekstraliga")

    def test_lineups_not_announced(self):
        for lineups in ([], None):
            match, _ = self.parse(page(lineups=lineups))
            self.assertEqual(len(match.riders), 16)
            self.assertFalse(any(r.name for r in match.riders))

    def test_errors(self):
        cases = {
            "error_wrong_competition": page(code="DMPJ"),
            "error_page_format": "<html></html>",
        }
        for key, html in cases.items():
            with self.subTest(key), self.assertRaises(AppError) as caught:
                self.parse(html)
            self.assertEqual(caught.exception.key, key)


class CityTest(unittest.TestCase):
    def test_city_of(self):
        cases = {
            "PRES GRUPA DEWELOPERSKA Toruń": "Toruń",
            "EBUT.PL STAL Gorzów": "Gorzów",
            "STELMET FALUBAZ Zielona Góra": "Zielona Góra",
            "MOONFIN MAGNUS Ostrów Wlkp.": "Ostrów Wlkp.",
            "Holsted Tigers": "Holsted Tigers",
            "MOTOR": "MOTOR",
        }
        for name, city in cases.items():
            self.assertEqual(city_of(name), city)


class LinkTest(unittest.TestCase):
    def test_accepted(self):
        for url in (
            "https://ekstraliga.pl/en/se/match/7735",
            "https://ekstraliga.pl/se/mecz/7735",
            "https://ekstraliga.pl/2se/mecz/6636",
            "https://ekstraliga.pl/en/2se/match/6636",
            " www.ekstraliga.pl/se/mecz/7735/?a=1#b ",
        ):
            with self.subTest(url):
                self.assertIsInstance(scraper_for(url, EKSTRALIGA), EkstraligaScraper)

    def test_rejected(self):
        for url in (
            "",
            "https://ekstraliga.pl/se",
            "https://example.com/se/mecz/7735",
            "https://ekstraliga.pl.example.com/se/mecz/7735",
            "https://[bad",
        ):
            with self.subTest(url), self.assertRaises(AppError):
                scraper_for(url, EKSTRALIGA)


class TimeZoneTest(unittest.TestCase):
    def test_clock_changes_in_2026(self):
        cases = {
            "2026-03-29T00:59:00+00:00": datetime(2026, 3, 29, 1, 59),
            "2026-03-29T01:00:00+00:00": datetime(2026, 3, 29, 3, 0),
            "2026-10-25T00:59:00+00:00": datetime(2026, 10, 25, 2, 59),
            "2026-10-25T01:00:00+00:00": datetime(2026, 10, 25, 2, 0),
        }
        for utc, local in cases.items():
            timestamp = datetime.fromisoformat(utc).timestamp()
            self.assertEqual(central_european_time(timestamp), local)


class NameSwapTest(unittest.TestCase):
    def test_parse(self):
        swaps = parse_swaps("# note\n\n Artem  LAGUTA -> Artiom Łaguta \n")
        self.assertEqual(swaps, {"artem laguta": "Artiom Łaguta"})

    def test_bad_line(self):
        for line in ("Artem Laguta", "Artem Laguta ->", "-> Artiom Łaguta"):
            with self.subTest(line), self.assertRaises(AppError):
                parse_swaps(line)


class LanguageTest(unittest.TestCase):
    def test_languages_have_the_same_texts(self):
        texts = Translator().texts
        for code in texts:
            self.assertEqual(texts[code].keys(), texts["pl"].keys(), code)


if __name__ == "__main__":
    unittest.main()
