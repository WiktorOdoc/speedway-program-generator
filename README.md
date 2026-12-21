<img alt="S" width=64 src="data/logos/icon.ico" /> 

# Speedway Program Generator

**English** | [Polski](README.pl.md)

A Windows app that makes printable speedway race cards in Polish or English. Paste a link to a meeting, check the lineup, and save a one-page A4 landscape PDF to fill in by hand.

Supports PGE Ekstraliga, Metalkas 2. Ekstraliga, Speedway Grand Prix (SGP), Speedway Euro Championship (SEC) and the Polish Individual Championship (IMP).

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

## Customisation

| File | What you can change |
| --- | --- |
| `data/theme.toml` | Colours, page margin, fonts, team logos on or off and how faint they are |
| `data/name_swaps.txt` | How riders' names are written, for example `Artem Laguta -> Artiom Łaguta` |
| `data/race_orders/` | Who rides in which heat, and in which helmet colour |
| `data/competitions/` | Match types, their rider numbers and supported sites |
| `data/lang/` | Texts in the app and on the race cards |

Name swaps apply on the next load and theme changes on the next **Generate**. Restart the app after changing the other files.

## Development

Run the tests with `python -m unittest`.

To support another site, add a scraper to `speedway/scrapers/`, list it in `SCRAPERS` in that folder's `__init__.py`, and add the site to the match type in `data/competitions/`. Only add sites that allow automated access.

A new competition with the same layout as an existing one only needs a file in `data/competitions/` and a race order in `data/race_orders/`.
