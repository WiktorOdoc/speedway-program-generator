<img alt="S" width=64 src="data/logos/icon.ico" /> 

# Generator programów żużlowych

[English](README.md) | **Polski**

Aplikacja Windows generująca programy zawodów żużlowych do druku, po polsku lub angielsku. Wklej link do zawodów, sprawdź skład i zapisz plik PDF (A4 w poziomie) do ręcznego wypełnienia.

Obsługuje PGE Ekstraligę, Metalkas 2. Ekstraligę, Speedway Grand Prix (SGP), Speedway Euro Championship (SEC) i Indywidualne Mistrzostwa Polski (IMP). Do pozostałych zawodów, np. lig szwedzkich i brytyjskich czy sparingów, służą własny mecz drużynowy i własne zawody indywidualne.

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

### Własne zawody

Nie mają linku do pobrania: wybierz format, wpisz wszystko ręcznie i naciśnij **Generuj**.

- **Własny mecz drużynowy** ma trzy układy biegów. Polski to 8 zawodników w drużynie i biegi nominowane 14 i 15. Szwedzki to 7 zawodników w drużynie, obie z numerami 1-7, i nominowany bieg 15. Brytyjski to 8 zawodników w drużynie, obie z numerami 1-8, i nominowany bieg 15. Zaznacz **Superbieg**, aby dodać bieg 16, także nominowany.
- **Własne zawody indywidualne** mają tabelę biegową nowej formuły GP albo klasyczną. Po niej może być 1 lub 2 półfinały albo 2 LCQ oraz finał. Można dodać bieg dodatkowy jako osobną tabelkę, bez numeru biegu i bez kolumny w tabeli. Można też wybrać od 0 do 2 rezerwowych, kolumnę z krajem lub klubem oraz to, czy pod ostatnimi biegami drukować zasady awansu.

Format można zmienić w każdej chwili bez utraty wpisanych danych.

## Konfiguracja

| Plik | Co można zmienić |
| --- | --- |
| `data/theme.toml` | Kolory, margines strony, czcionki, włączanie herbów i ich przezroczystość |
| `data/name_swaps.txt` | Zapis nazwisk zawodników, np. `Artem Laguta -> Artiom Łaguta` |
| `data/race_orders/` | Kto jedzie w którym biegu i w jakim kolorze kasku |
| `data/competitions/` | Rodzaje zawodów, numery zawodników i obsługiwane strony |
| `data/lang/` | Teksty w aplikacji i na programach |

Zamiany nazwisk działają przy następnym pobraniu składu, a zmiany wyglądu przy następnym **Generuj**. Po zmianie pozostałych plików uruchom aplikację ponownie.

Aby dodać układ meczu drużynowego, np. innej ligi, umieść tabelę biegową w `data/race_orders/` i wpisz ją w `layouts` w pliku `data/competitions/custom_team.json`. Jeśli obie drużyny mają te same numery, gospodarze muszą jechać w kaskach czerwonym i niebieskim. Półfinały, LCQ i opisy awansu są w pliku `data/competitions/custom_individual.json`. Logo własnych zawodów indywidualnych można zapisać jako `data/logos/custom_individual.png`.

## Dla programistów

Testy uruchamia się poleceniem `python -m unittest`.

Aby dodać obsługę kolejnej strony, dodaj scraper w `speedway/scrapers/`, wpisz go na listę `SCRAPERS` w pliku `__init__.py` w tym folderze i dodaj stronę do rodzaju zawodów w `data/competitions/`. Dodawaj tylko strony, które pozwalają na automatyczny dostęp.

Nowe rozgrywki o takim samym układzie jak istniejące wymagają tylko pliku w `data/competitions/` i tabeli biegowej w `data/race_orders/`.
