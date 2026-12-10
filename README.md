# Speedway Program Generator

A small Windows app that makes printable speedway race cards. Paste a link to a meeting, check the lineup, and save a one-page A4 landscape PDF to fill in by hand at the stadium or in front of the TV.

Supported meetings:

- PGE Ekstraliga
- Speedway Grand Prix (SGP)
- Speedway Euro Championship (SEC)

The app and the race cards are available in Polish and English. The cards use light colours to save ink.

## Installation

You need Windows and Python 3.11 or newer.

1. Install Python from [python.org](https://www.python.org/downloads/) or the Microsoft Store. In the python.org installer, tick **Add python.exe to PATH**.
2. Download this project and unpack it anywhere.
3. Install ReportLab, the only extra package the app needs:

   ```
   python -m pip install reportlab
   ```

4. Double-click `run.bat` to start the app.

To start it from the desktop, right-click `run.bat` and choose **Send to > Desktop (create shortcut)**. On Windows 11, this is under **Show more options**.

## Usage

The app opens in Polish. To switch to English, use the **Język** list in the top right corner. The race card is made in the language you select.

1. Choose the **Match type**.
2. Paste the link to the meeting and press **Load lineup**. To find the meeting, click the site name under the link box.
3. Check the lineup and correct anything you like. You can also skip the link and type everything in yourself.
4. Press **Generate** and choose where to save the PDF.
5. Print it on A4 paper in landscape.

### Example links

| Match type | Example link | What is loaded |
| --- | --- | --- |
| PGE Ekstraliga | https://ekstraliga.pl/se/mecz/7735 | Teams, logos, coaches, riders, round, stadium, date |
| SGP | https://fimspeedway.com/rounds/2026-dewalt-fim-speedway-gp-of-poland-torun | Event name, riders with numbers and countries, round, stadium, date |
| SEC | https://pl.speedwayeuro.com/posts/lista-startowa-na-pardubice/2271 | Riders with numbers and countries |

Links to the English pages work too:

- Ekstraliga: https://ekstraliga.pl/en/se/match/7735
- SEC: https://speedwayeuro.com/posts/starting-list-for-pardubice/1622

### Good to know

- **The lineup must be published first.** If you load an Ekstraliga or SGP meeting too early, you get the meeting details without riders. Try again later or type the riders in.
- **SEC links must lead to the post with the start list**, not to another news post. Type in the event name, round, stadium and date yourself.
- **SEC numbers:** if exactly one of the 16 main riders has no number and nobody has 16, that rider is taken to be the wild card and gets 16. Check it before printing.

## Customisation

These are text files that you can open in Notepad.

| File | What you can change |
| --- | --- |
| `data/theme.toml` | Colours, page margin, fonts, team logos on or off |
| `data/name_swaps.txt` | How riders' names are written, for example `Artem Laguta -> Artiom Łaguta` |
| `data/race_orders/` | Who rides in which heat, and in which helmet colour |
| `data/competitions/` | Match types, their rider numbers and supported sites |
| `data/lang/` | Texts in the app and on the race cards |

Name swaps apply the next time you load a lineup, and colours the next time you press **Generate**. Restart the app after changing the other files.

## Troubleshooting

- **Nothing happens, or Windows cannot find `pythonw`:** Python is not installed or not on PATH. Install it again with **Add python.exe to PATH** ticked.
- **`No module named 'reportlab'`:** run the `pip` command from the installation steps. If you have several versions of Python, use the one that `python` starts.
- **"No match data found":** the site may have changed its format. You can still type the lineup in and generate the card.
- **The file could not be saved:** close the PDF if it is open in another program, then try again.

## Development

Run the tests from the project folder:

```
python -m unittest
```

To support another site, add a scraper to `speedway/scrapers/`, list it in `SCRAPERS` in that folder's `__init__.py`, and add the site to the match type in `data/competitions/`. Only add sites that allow automated access.

A new competition with the same layout as an existing one only needs a file in `data/competitions/` and a race order in `data/race_orders/`.
