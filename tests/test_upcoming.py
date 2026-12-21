import json
import unittest
from datetime import date, datetime, time, timezone
from unittest import mock

from speedway import upcoming
from speedway.errors import AppError

from speedway.meetings import Meeting
from speedway.scrapers.ekstraliga import EkstraligaScraper
from speedway.scrapers.fim import FimScraper
from speedway.upcoming import next_event, this_week, week_end


def meetings(*days):
    return [Meeting(date(2027, 4, day), None, ("A", "B"), "1", "", False) for day in days]


def days(found):
    return [meeting.day.day for meeting in found]


class WeekTest(unittest.TestCase):
    def test_week_end(self):
        # 5 April 2027 is a Monday. Monday and Tuesday reach a week further.
        ends = {5: 13, 6: 13, 7: 13, 8: 13, 9: 13, 10: 13, 11: 13, 12: 20, 13: 20, 14: 20}
        for day, end in ends.items():
            self.assertEqual(week_end(date(2027, 4, day)), date(2027, 4, end), day)

    def test_this_week(self):
        listed = meetings(2, 16, 9, 13, 14)
        self.assertEqual(days(this_week(listed, date(2027, 4, 9))), [9, 13])

    def test_the_next_week_with_matches(self):
        listed = meetings(23, 27, 28, 30)
        self.assertEqual(days(this_week(listed, date(2027, 4, 7))), [23, 27])
        self.assertEqual(this_week(listed, date(2027, 5, 1)), [])

    def test_next_event(self):
        listed = meetings(30, 17, 16, 2)
        self.assertEqual(days(next_event(listed, date(2027, 4, 5))), [16, 17])
        self.assertEqual(next_event(listed, date(2027, 5, 1)), [])


class SeasonEndTest(unittest.TestCase):
    """When this season is over, next year's calendar is tried."""

    def league(self, this_season, next_season, day=date(2027, 10, 30)):
        def calendar(_self, _code, year):
            found = this_season if year == day.year else next_season
            if isinstance(found, Exception):
                raise found
            return found

        with mock.patch.object(EkstraligaScraper, "calendar", calendar), \
                mock.patch.object(upcoming, "today", lambda: day):
            return upcoming._league("pgee")

    def test_next_year_without_matches(self):
        empty_page = AppError("error_page_format")
        self.assertEqual(self.league(meetings(9), empty_page), [])
        self.assertEqual(self.league(meetings(9), []), [])

    def test_real_problems_are_still_reported(self):
        for this_season, next_season in (
            (AppError("error_page_format"), []),
            ([], AppError("error_page_format")),
            (meetings(9), AppError("error_network", reason="offline")),
        ):
            with self.assertRaises(AppError):
                self.league(this_season, next_season)


class CalendarTest(unittest.TestCase):
    def test_ekstraliga(self):
        def event(number, utc):
            stamp = datetime.fromisoformat(utc).replace(tzinfo=timezone.utc).timestamp()
            return {"id": number, "datetime_schedule": stamp * 1000, "round": 1,
                    "name": {"pl": "Unia Leszno - Sparta Wrocław"},
                    "season": 2027, "match_type_id": 1,
                    "card_teams": [{"no": 2, "team_id": 3}, {"no": 1, "team_id": 6}]}

        events = [event(1, "2027-04-09 16:00"), event(2, "2027-04-10 22:00")]
        text = "".join(json.dumps({"event": e}, separators=(",", ":")) for e in events)
        page = (f"<script>self.__next_f.push([1,{json.dumps(text)}])</script>"
                '<a href="/se/mecz/1">x</a><a href="/se/ekstraliga-app">y</a>')
        first, second = EkstraligaScraper().parse_calendar(page)
        self.assertEqual((first.day, first.start, first.ready), (date(2027, 4, 9), time(18), True))
        self.assertEqual(first.names, ("Unia Leszno", "Sparta Wrocław"))
        # Midnight in Poland stands for a time that has not been set.
        self.assertEqual((second.day, second.start, second.ready), (date(2027, 4, 11), None, False))
        self.assertEqual(second.url, "https://ekstraliga.pl/se/mecz/2")
        self.assertEqual(  # home first
            [urls[0].rsplit("/", 1)[1] for urls in first.logo_urls],
            ["6_2027_1_128x128.png", "3_2027_1_128x128.png"],
        )

    def test_grand_prix(self):
        rounds = [{"title": "GP of Croatia", "slug": "croatia", "seasonOffset": 1,
                   "startsAt": "2027-05-01 19:00:00"}]
        data = json.dumps({"props": {"pageProps": {"initialRounds": rounds}}})
        page = f'<script id="__NEXT_DATA__" type="application/json">{data}</script>'
        [meeting] = FimScraper().parse_calendar(page)
        self.assertEqual((meeting.day, meeting.start), (date(2027, 5, 1), time(19)))
        self.assertEqual(meeting.url, "https://fimspeedway.com/rounds/croatia")


if __name__ == "__main__":
    unittest.main()
