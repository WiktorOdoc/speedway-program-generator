"""How race cards are drawn, with made-up matches instead of those in data/."""
import unittest
from unittest import mock

from speedway.i18n import Translator
from speedway.models import Heat, HeatEntry, IndividualMatch, Rider, Team, TeamMatch
from speedway.race_card import Theme, create_race_card, suggested_file_name
from speedway.race_card.individual import IndividualRaceCard
from speedway.race_card.team import TeamRaceCard

PAIR = (HeatEntry("red", 1), HeatEntry("white", 1))
FOUR = tuple(HeatEntry(helmet) for helmet in ("red", "blue", "white", "yellow"))


def team_match():
    """Both teams have the numbers 1-8."""
    numbers = list(range(1, 9))
    return TeamMatch(home=Team.empty(numbers), away=Team.empty(numbers))


def render(card):
    """The texts drawn on a card."""
    with mock.patch.object(card, "text") as text:
        card.render()
    return [call.args[4] for call in text.call_args_list]


class TeamCardTest(unittest.TestCase):
    def card(self, match, heats):
        return TeamRaceCard(match, heats, Translator(), Theme.load())

    def test_same_numbers_in_both_teams(self):
        match = team_match()
        match.home.riders[0].name, match.away.riders[0].name = "Home rider", "Away rider"
        texts = render(self.card(match, (Heat(1, PAIR),)))
        for name in ("Home rider", "Away rider"):  # in the table and in the heat
            self.assertEqual(texts.count(name), 2, name)

    def test_nominated_heats(self):
        scheduled = tuple(Heat(number, FOUR) for number in range(1, 15))
        nominated = [Heat(number, FOUR, nominated=True) for number in (15, 16)]
        for count, joined in ((1, False), (2, True)):  # two do not fit below the others
            card = self.card(team_match(), scheduled + tuple(nominated[:count]))
            render(card)
            self.assertEqual(card.continued, joined)
            columns = [name for name in card.team_columns if name.startswith("heat")]
            self.assertEqual(columns, ["heat 15", "heat 16"][:count])

    def test_any_number_of_heats(self):
        for count in (1, 2, 20):
            heats = tuple(Heat(number, PAIR) for number in range(1, count + 1))
            with self.subTest(heats=count):
                pdf = create_race_card(team_match(), heats, Translator())
                self.assertIn(b"/Count 1", pdf)


class IndividualCardTest(unittest.TestCase):
    def test_run_off_has_no_number_or_column(self):
        match = IndividualMatch(entrants=[Rider(1), Rider(2)])
        main = Heat(1, (HeatEntry("red", 1), HeatEntry("blue", 2)))
        run_off = Heat(None, FOUR, nominated=True, names={"pl": "Extra"})
        plain, extra = (
            IndividualRaceCard(match, heats, Translator("pl"), Theme.load())
            for heats in ((main,), (main, run_off))
        )
        render(plain)
        self.assertIn("Extra", render(extra))  # the title alone, without a heat number
        self.assertEqual(extra._columns(), plain._columns())


class FileNameTest(unittest.TestCase):
    def test_file_name(self):
        match = team_match()
        self.assertEqual(suggested_file_name(match), "speedway.pdf")
        match.home.name, match.away.name = "A/B", "C"
        self.assertEqual(suggested_file_name(match), "A_B - C.pdf")


if __name__ == "__main__":
    unittest.main()
