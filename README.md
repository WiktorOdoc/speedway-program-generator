<img alt="S" width=64 src="data/logos/icon.ico" /> 

# Speedway Program Generator

**English** | [Polski](README.pl.md)

A Windows app that makes printable speedway race cards in Polish or English. Paste a link to a meeting, check the lineup, and save a one-page A4 landscape PDF to fill in by hand.

Supports PGE Ekstraliga, Metalkas 2. Ekstraliga, Speedway Grand Prix (SGP), Speedway Euro Championship (SEC) and the Polish Individual Championship (IMP). For anything else, such as Swedish and British leagues or sparrings, make a custom team match or individual meeting.

## Setup

You need Python 3.11 or newer and ReportLab:

```
python -m pip install reportlab
```

Then double-click `RUN.bat`.

For a desktop shortcut with an icon, double-click `create_shortcut.bat`.

## Usage

The app opens in Polish. To switch to English, use the **Język** list. The race card is made in the selected language.

**Upcoming matches**, at the top of the match type list, shows the coming PGE Ekstraliga, 2. Ekstraliga and SGP meetings. Click one to load it. The logo in the top left brings you back here, and reloads the list if you are already on it. Those in bold blue have a lineup available.

To show a competition's logo there and on its race card, save it as `data/logos/<competition>.png`, for example `data/logos/sgp.png`. A transparent background works best. A file named `<competition>.local.png` is used instead and is not committed, for logos you may not share.

1. Choose the **Match type**.
2. Paste the link to the meeting and press **Load lineup**, or type everything in yourself.
3. Check the lineup and press **Generate**.

| Match type | Example link | What is loaded |
| --- | --- | --- |
| PGE / Metalkas 2. Ekstraliga | https://ekstraliga.pl/se/mecz/6972 | Teams, logos, coaches, managers, riders, round, stadium, date |
| SGP | https://fimspeedway.com/rounds/2026-dewalt-fim-speedway-gp-of-poland-torun | Event name, riders with numbers and countries, round, stadium, date |
| SEC | https://pl.speedwayeuro.com/posts/lista-startowa-na-pardubice/2271 | Riders with numbers and countries |
| IMP | https://speedwayimp.pl/posts/lista-startowa-na-3-final-imp-w-ostrowie-wielkopolskim/214 | Riders with numbers |

- Ekstraliga and SGP riders load only once the lineup is published.
- SEC and IMP links must lead to the post with the start list. Type in the event name, round, stadium and date yourself.

### Custom matches

These have no link to load: pick the format, type everything in and press **Generate**.

- **Custom team match** has three heat layouts. The Polish one has 8 riders a team and nominated heats 14 and 15. The Swedish one has 7 a team, both numbered 1-7, and nominated heat 15. The British one has 8 a team, both numbered 1-8, and nominated heat 15. Tick **Superheat** to add heat 16, which is also nominated.
- **Custom individual** has the heats of the new GP formula or the classic ones. After them you can have 1 or 2 semi-finals or 2 LCQs, and a final. A run-off can be added as a box of its own, without a heat number or a column in the table. You can also choose 0 to 2 reserves, a country or club column, and whether to print who qualifies under the last heats.

You can change the format at any time without losing what you have typed.

## Customisation

| File | What you can change |
| --- | --- |
| `data/theme.toml` | Colours, page margin, fonts, team logos on or off and how faint they are |
| `data/name_swaps.txt` | How riders' names are written, for example `Artem Laguta -> Artiom Łaguta` |
| `data/race_orders/` | Who rides in which heat, and in which helmet colour |
| `data/competitions/` | Match types, their rider numbers and supported sites |
| `data/lang/` | Texts in the app and on the race cards |

Name swaps apply on the next load and theme changes on the next **Generate**. Restart the app after changing the other files.

To add a team layout, for example for another league, put its race order in `data/race_orders/` and list it under `layouts` in `data/competitions/custom_team.json`. If both teams use the same numbers, the home team must be red and blue. The semi-finals, LCQs and their qualifying notes are in `data/competitions/custom_individual.json`. A logo for custom individual meetings can be saved as `data/logos/custom_individual.png`.

## Development

Run the tests with `python -m unittest`.

To support another site, add a scraper to `speedway/scrapers/`, list it in `SCRAPERS` in that folder's `__init__.py`, and add the site to the match type in `data/competitions/`. Only add sites that allow automated access.

A new competition with the same layout as an existing one only needs a file in `data/competitions/` and a race order in `data/race_orders/`.
