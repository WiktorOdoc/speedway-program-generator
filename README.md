<img alt="S" width=64 src="data/logos/icon.ico" /> 

# Speedway Program Generator

**English** | [Polski](README.pl.md)

A Windows app that makes printable one-page speedway race cards in Polish or English, to fill in by hand.

- **Loaded from a link:** PGE Ekstraliga, Metalkas 2. Ekstraliga, SGP, SEC and IMP
- **Typed in yourself:** custom team matches (Polish, Swedish or British league layout) and custom individual meetings

## Setup

You need Python 3.11 or newer:

```
python -m pip install reportlab pypdfium2
```

Then double-click `RUN.bat`. For a desktop shortcut, double-click `create_shortcut.bat`.

## Usage

1. Click a meeting under **Upcoming matches** (bold blue ones have lineups), or choose a **Match type**.
2. Paste a link and press **Load lineup**, or type everything in.
3. Press **Generate** to save the PDF.

**Preview** shows the race card while you edit it. Scroll to zoom, right-click to save.

The app opens in Polish. The **Język** list switches both the app and the race cards to English.

| Match type | Example link | What is loaded |
| --- | --- | --- |
| PGE / Metalkas 2. Ekstraliga | https://ekstraliga.pl/se/mecz/6972 | All match details and lineups |
| SGP | https://fimspeedway.com/rounds/2026-dewalt-fim-speedway-gp-of-poland-torun | All event details and riders |
| SEC | https://pl.speedwayeuro.com/posts/lista-startowa-na-pardubice/2271 | Riders only |
| IMP | https://speedwayimp.pl/posts/lista-startowa-na-3-final-imp-w-ostrowie-wielkopolskim/214 | Riders only |

Riders can be loaded once they are announced. For SEC and IMP, use the link to the post with the start list.

## Customisation

| File | What you can change |
| --- | --- |
| `data/theme.toml` | Colours, margin, fonts and logos |
| `data/name_swaps.txt` | How riders' names are written |
| `data/race_orders/` | Heats and helmet colours |
| `data/competitions/` | Match types, custom layouts and formats |
| `data/lang/` | Texts |
| `data/logos/` | Competition logos, such as `sgp.png` (`sgp.local.png` to keep one out of Git) |

Restart the app after changing race orders, competitions or texts.

## Development

Run the tests with `python -m unittest`. They also catch mistakes in edited data, such as a helmet used twice in a heat.

- **New competition:** add a file to `data/competitions/` and a race order to `data/race_orders/`.
- **New team layout:** add a race order and list it in `data/competitions/custom_team.json`. The home team rides in red and blue.
- **New site:** add a scraper to `speedway/scrapers/`, list it in `SCRAPERS` there and add the site to its competition. Only use sites that allow automated access.
