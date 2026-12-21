<img alt="S" width=64 src="data/logos/icon.ico" /> 

# Generator programów żużlowych

[English](README.md) | **Polski**

Aplikacja Windows generująca programy zawodów żużlowych do druku, po polsku lub angielsku. Wklej link do zawodów, sprawdź skład i zapisz plik PDF (A4 w poziomie) do ręcznego wypełnienia.

Obsługuje PGE Ekstraligę, Metalkas 2. Ekstraligę, Speedway Grand Prix (SGP), Speedway Euro Championship (SEC) i Indywidualne Mistrzostwa Polski (IMP).

## Instalacja

Potrzebny jest Python 3.11 lub nowszy oraz ReportLab:

```
python -m pip install reportlab
```

Następnie kliknij dwukrotnie `RUN.bat`.

Aby utworzyć na pulpicie skrót z ikoną, kliknij dwukrotnie `create_shortcut.bat`.

## Użycie

Aplikacja uruchamia się po polsku. Język można zmienić na liście **Język**. Program zawodów powstaje w wybranym języku.

**Nadchodzące zawody**, na górze listy rodzajów zawodów, pokazują najbliższe mecze PGE Ekstraligi i 2. Ekstraligi oraz rundy SGP. Kliknij zawody, aby je pobrać. Logo w lewym górnym rogu wraca do tej listy, a gdy już na niej jesteś, odświeża ją. Te pogrubione na niebiesko mają dostępny skład.

Aby logo rozgrywek pojawiło się tam i w programie, zapisz je jako `data/logos/<rozgrywki>.png`, na przykład `data/logos/sgp.png`. Najlepiej z przezroczystym tłem. Plik `<rozgrywki>.local.png` ma pierwszeństwo i nie trafia do repozytorium, więc nadaje się na logo, którego nie możesz udostępniać.

1. Wybierz **Rodzaj zawodów**.
2. Wklej link do zawodów i naciśnij **Pobierz skład** albo wpisz wszystko ręcznie.
3. Sprawdź skład i naciśnij **Generuj**.

| Rodzaj zawodów | Przykładowy link | Co jest pobierane |
| --- | --- | --- |
| PGE / Metalkas 2. Ekstraliga | https://ekstraliga.pl/se/mecz/6972 | Drużyny, herby, trenerzy, menedżerowie, zawodnicy, runda, stadion, data |
| SGP | https://fimspeedway.com/rounds/2026-dewalt-fim-speedway-gp-of-poland-torun | Nazwa zawodów, zawodnicy z numerami i krajami, runda, stadion, data |
| SEC | https://pl.speedwayeuro.com/posts/lista-startowa-na-pardubice/2271 | Zawodnicy z numerami i krajami |
| IMP | https://speedwayimp.pl/posts/lista-startowa-na-3-final-imp-w-ostrowie-wielkopolskim/214 | Zawodnicy z numerami |

- Zawodnicy w Ekstralidze i SGP pobierają się dopiero po opublikowaniu składów awizowanych.
- Link do SEC lub IMP musi prowadzić do wpisu z listą startową. Nazwę zawodów, rundę, stadion i datę wpisz samodzielnie.

## Konfiguracja

| Plik | Co można zmienić |
| --- | --- |
| `data/theme.toml` | Kolory, margines strony, czcionki, włączanie herbów i ich przezroczystość |
| `data/name_swaps.txt` | Zapis nazwisk zawodników, np. `Artem Laguta -> Artiom Łaguta` |
| `data/race_orders/` | Kto jedzie w którym biegu i w jakim kolorze kasku |
| `data/competitions/` | Rodzaje zawodów, numery zawodników i obsługiwane strony |
| `data/lang/` | Teksty w aplikacji i na programach |

Zamiany nazwisk działają przy następnym pobraniu składu, a zmiany wyglądu przy następnym **Generuj**. Po zmianie pozostałych plików uruchom aplikację ponownie.

## Dla programistów

Testy uruchamia się poleceniem `python -m unittest`.

Aby dodać obsługę kolejnej strony, dodaj scraper w `speedway/scrapers/`, wpisz go na listę `SCRAPERS` w pliku `__init__.py` w tym folderze i dodaj stronę do rodzaju zawodów w `data/competitions/`. Dodawaj tylko strony, które pozwalają na automatyczny dostęp.

Nowe rozgrywki o takim samym układzie jak istniejące wymagają tylko pliku w `data/competitions/` i tabeli biegowej w `data/race_orders/`.
