import json
import unittest
from datetime import datetime
from itertools import combinations

from speedway.competitions import load_competitions
from speedway.errors import AppError
from speedway.i18n import Translator
from speedway.scrapers import scraper_for
from speedway.scrapers.fim import FimScraper
from speedway.scrapers.imp import ImpScraper, club_code
from speedway.scrapers.sec import (
    SecScraper,
    assign_numbers,
    find_number,
    parse_numbers,
    season_url,
)

COMPETITIONS = {c.id: c for c in load_competitions()}
EKSTRALIGA, SGP, SEC, IMP = (COMPETITIONS[key] for key in ("ekstraliga", "sgp", "sec", "imp"))

# The gates of riders 1-16 in their five rides, as published for 2027.
SGP_GATES = (
    "DACBA ACBDA BCDAB CBADC DBACA BDACA CABDB ADBCB "
    "ADCBD DACBD CBDAB BCDAD ACDBC DBACD BDCAC CABDC"
).split()


class RaceOrderTest(unittest.TestCase):
    def test_everyone_meets_once_in_the_same_heats(self):
        for competition in (SGP, SEC):
            main = [heat for heat in competition.heats if not heat.nominated]
            pairs = [
                frozenset(pair)
                for heat in main
                for pair in combinations([entry.number for entry in heat.entries], 2)
            ]
            self.assertEqual((len(main), len(pairs), len(set(pairs))), (20, 120, 120))
            for heat in competition.heats:
                self.assertEqual(len({entry.helmet for entry in heat.entries}), 4)
        for sgp, sec in zip(SGP.heats[:20], SEC.heats[:20]):
            self.assertEqual({e.number for e in sgp.entries}, {e.number for e in sec.entries})

    def test_sgp_gates(self):
        gates = {"red": "A", "blue": "B", "white": "C", "yellow": "D"}
        entries = [entry for heat in SGP.heats for entry in heat.entries]
        for number, expected in enumerate(SGP_GATES, start=1):
            rides = "".join(gates[e.helmet] for e in entries if e.number == number)
            self.assertEqual(rides, expected, number)


def fim_page(draw, slug="sgp"):
    event = {
        "title": "SGP of Poland - Torun",
        "seasonOffset": 9,
        "startsAt": "2027-09-25 19:00:00",
        "venue": {"title": "Torun - Motoarena Toruń"},
        "championships": [{"slug": slug, "title": slug.upper()}],
        "drawEntries": draw,
    }
    data = json.dumps({"props": {"pageProps": {"round": event}}})
    return f'<script id="__NEXT_DATA__" type="application/json">{data}</script>'


class FimTest(unittest.TestCase):
    def test_event(self):
        person = {"firstName": "Bartosz", "lastName": "Zmarzlik", "country": {"cio_code": "POL"}}
        draw = [{"entry": {"number": "95", "object": person}}]
        match = FimScraper().parse(fim_page(draw), SGP)
        self.assertEqual(match.date, datetime(2027, 9, 25, 19, 0))
        self.assertEqual((match.stadium, match.round), ("Motoarena Toruń", "9"))
        first = match.riders[0]
        self.assertEqual(
            (first.name, first.racing_number, first.country), ("Bartosz Zmarzlik", "95", "POL")
        )
        self.assertEqual(len(match.riders), 18)

    def test_no_draw_yet(self):
        for draw in ([], None):
            match = FimScraper().parse(fim_page(draw), SGP)
            self.assertFalse(any(rider.name for rider in match.riders))

    def test_errors(self):
        cases = {"error_wrong_competition": fim_page([], "sgp2"), "error_page_format": "<p>"}
        for key, page in cases.items():
            with self.assertRaises(AppError) as caught:
                FimScraper().parse(page, SGP)
            self.assertEqual(caught.exception.key, key)


class SecTest(unittest.TestCase):
    def test_start_list(self):
        names = ["Adam Ellis (Great Britain)", "\u200b\u200bVáclav Milík (Czech Republic)", "No Country"]
        names += [f"Rider {chr(64 + n)} (Atlantis)" for n in range(4, 19)]
        listed = "<br />".join(f"{n}. {name}" for n, name in enumerate(names, start=1))
        riders = SecScraper().parse(f"<p>Starting list:</p><p>{listed}</p><p>1. x</p>", SEC).riders
        self.assertEqual(
            [(rider.name, rider.country) for rider in riders[:4]],
            [("Adam Ellis", "GBR"), ("Václav Milík", "CZE"), ("No Country", ""),
             ("Rider D", "Atlantis")],
        )
        self.assertEqual(riders[17].name, "Rider R")

    def test_no_list(self):
        for page in ("", "<p>1. Adam Ellis</p><p>2. Leon Madsen</p>"):
            with self.assertRaises(AppError):
                SecScraper().parse(page, SEC)

    def test_numbers(self):
        def player(first_name, surname, number):
            return (
                f'<a class="single-player-box"><span class="s-14"> {first_name} </span>'
                f'<span class="s-18"> {surname} </span>'
                f'<div class="rounded-circle x" style="y"> {number} </div></a>'
            )

        numbers = parse_numbers(
            player("Andžejs", "Ļebedevs", 29) + player("Kai", "Huckenbeck", "")
            + player("Nazar", "Partnitskyi", 785) + player("Piotr", "Pawlicki", 777)
        )
        for name, number in {
            "Andzejs Lebedevs": "29",
            "Nazar Parnitskyi": "785",
            "Piotr Pawlicki": "777",
            "Przemysław Pawlicki": "",
            "Kai Huckenbeck": "",
        }.items():
            self.assertEqual(find_number(name, numbers), number, name)


    def assigned(self, numbers):
        """Racing numbers of 18 riders, if the site has these for the first ones."""
        riders = SEC.empty_match().riders
        for rider in riders:
            rider.name = chr(64 + rider.number) * 8
        assign_numbers(riders, {r.name.casefold(): n for r, n in zip(riders, numbers)})
        return [rider.racing_number for rider in riders]

    def test_wild_card_and_reserves(self):
        known = [f"{number}" for number in range(101, 116)]
        self.assertEqual(self.assigned(known), [*known, "16", "17", "18"])
        # Two unknown riders, or 16 already taken: no guessing.
        self.assertEqual(self.assigned(known[:14]), [*known[:14], "", "", "17", "18"])
        taken = ["16", *known[1:]]
        self.assertEqual(self.assigned(taken), [*taken, "", "17", "18"])

    def test_season(self):
        page = '<a class="x" href="https://pl.speedwayeuro.com/players/16">2027</a>'
        page += '<a class="x" href="https://pl.speedwayeuro.com/players/4">2026</a>'
        players = SecScraper.players_url
        self.assertEqual(season_url(page, players, "2026"), "https://pl.speedwayeuro.com/players/4")
        self.assertIsNone(season_url(page, players, "2030"))


class ImpTest(unittest.TestCase):
    def test_start_list_has_clubs_instead_of_countries(self):
        lines = [f"Rider {chr(64 + n)} (Some Club Leszno)" for n in range(1, 17)]
        lines[1] = "Dzika karta (TBA)"
        lines[11] = "Dominik Kubera (Stelmet Falubaz Zielona Gora"  # as on the site
        listed = "<br />".join(f"{n}. {line}" for n, line in enumerate(lines, start=1))
        riders = ImpScraper().parse(f"<p>{listed}</p>", IMP).riders
        self.assertEqual(
            [(riders[i].name, riders[i].country) for i in (0, 1, 11)],
            [("Rider A", "LES"), ("", ""), ("Dominik Kubera", "ZIE")],
        )

    def test_club_codes(self):
        for club, code in {
            "Krono-Plast Włókniarz Częstochowa": "CZE",
            "Stelmet Falubaz Zielona Góra": "ZIE",
            "Moonfin Magnus Ostrów Wlkp.": "OST",
            "H.Skrzydlewska Orzeł Łódź": "LOD",
            "": "",
        }.items():
            self.assertEqual(club_code(club), code, club)

    def test_link(self):
        url = "https://speedwayimp.pl/posts/lista-startowa-na-final/214"
        self.assertEqual(scraper_for(url, IMP).site, "speedwayimp.pl")
        with self.assertRaises(AppError):
            scraper_for(url, SEC)


class LinkTest(unittest.TestCase):
    def test_sites_depend_on_the_competition(self):
        fim = "https://www.fimspeedway.com/rounds/2027-fim-speedway-gp-of-poland-torun"
        post = "speedwayeuro.com/posts/starting-list-for-pardubice/1622"
        self.assertEqual(scraper_for(fim, SGP).site, "fimspeedway.com")
        for url in (post, f"https://pl.{post}", f"https://www.{post}"):
            self.assertEqual(scraper_for(url, SEC).site, "speedwayeuro.com")
        for url, competition in (
            (fim, SEC),
            (fim, EKSTRALIGA),
            (post, SGP),
            ("https://ekstraliga.pl/se/mecz/7735", SGP),
            ("https://fimspeedway.com/results/qualifications/x", SGP),
            ("https://speedwayeuro.com/posts/articles", SEC),
        ):
            with self.subTest(url), self.assertRaises(AppError):
                scraper_for(url, competition)

    def test_every_site_links_to_its_meetings(self):
        for competition in COMPETITIONS.values():
            for source in competition.sources.values():
                for language in Translator().languages:
                    for _text, url in source.meetings_links(language):
                        self.assertTrue(url.startswith("https://") and "{" not in url)


if __name__ == "__main__":
    unittest.main()
