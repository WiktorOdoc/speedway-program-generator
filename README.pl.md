<img alt="S" width=64 src="data/logos/icon.ico" /> 

# Generator programów żużlowych

[English](README.md) | **Polski**

Aplikacja Windows tworząca jednostronicowe programy żużlowe do druku i ręcznego wypełnienia, po polsku lub angielsku.

- **Pobierane z linku:** PGE Ekstraliga, Metalkas 2. Ekstraliga, SGP, SEC i IMP
- **Wpisywane ręcznie:** własne mecze drużynowe (układ ligi polskiej, szwedzkiej lub brytyjskiej) i własne zawody indywidualne

## Instalacja

Potrzebny jest Python 3.11 lub nowszy:

```
python -m pip install reportlab pypdfium2
```

Następnie kliknij dwukrotnie `RUN.bat`. Skrót na pulpicie utworzy `create_shortcut.bat`.

## Użycie

1. Kliknij zawody na liście **Nadchodzące zawody** (pogrubione na niebiesko mają składy) albo wybierz **Rodzaj zawodów**.
2. Wklej link i naciśnij **Pobierz skład** albo wpisz wszystko ręcznie.
3. Naciśnij **Generuj**, aby zapisać PDF.

**Podgląd** pokazuje program podczas edycji. Kółko myszy powiększa, prawy przycisk pozwala zapisać.

Aplikacja uruchamia się po polsku. Lista **Język** zmienia język aplikacji i programów.

| Rodzaj zawodów | Przykładowy link | Co jest pobierane |
| --- | --- | --- |
| PGE / Metalkas 2. Ekstraliga | https://ekstraliga.pl/se/mecz/6972 | Wszystkie dane meczu i składy |
| SGP | https://fimspeedway.com/rounds/2026-dewalt-fim-speedway-gp-of-poland-torun | Wszystkie dane zawodów i zawodnicy |
| SEC | https://pl.speedwayeuro.com/posts/lista-startowa-na-pardubice/2271 | Tylko zawodnicy |
| IMP | https://speedwayimp.pl/posts/lista-startowa-na-3-final-imp-w-ostrowie-wielkopolskim/214 | Tylko zawodnicy |

Zawodników można pobrać po ogłoszeniu składów. W przypadku SEC i IMP użyj linku do wpisu z listą startową.

## Konfiguracja

| Plik | Co można zmienić |
| --- | --- |
| `data/theme.toml` | Kolory, margines, czcionki i herby |
| `data/name_swaps.txt` | Zapis nazwisk zawodników |
| `data/race_orders/` | Biegi i kolory kasków |
| `data/competitions/` | Rodzaje zawodów, własne układy i formaty |
| `data/lang/` | Teksty |
| `data/logos/` | Logo rozgrywek, np. `sgp.png` (`sgp.local.png`, aby nie trafiło do Gita) |

Po zmianie tabel biegowych, rozgrywek lub tekstów uruchom aplikację ponownie.

## Dla programistów

Testy uruchamia się poleceniem `python -m unittest`. Wykrywają też błędy w edytowanych danych, np. powtórzony kask w biegu.

- **Nowe rozgrywki:** dodaj plik w `data/competitions/` i tabelę biegową w `data/race_orders/`.
- **Nowy układ meczu drużynowego:** dodaj tabelę biegową i wpisz ją w `data/competitions/custom_team.json`. Gospodarze jadą w kaskach czerwonym i niebieskim.
- **Nowa strona:** dodaj scraper w `speedway/scrapers/`, wpisz go tam na listę `SCRAPERS` i dodaj stronę do rozgrywek. Korzystaj tylko ze stron, które pozwalają na automatyczny dostęp.
