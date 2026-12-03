# Pięć polskich badań opinii

Każda definicja zawiera datowane pytanie i 20 profili. Uruchom z katalogu
głównego projektu, aby dołączyć wspólny graf i harmonogram, sprawdzić schematy
oraz obliczyć identyfikatory scenariuszy:

```sh
uv run --locked python scenarios/poland/prepare.py
```

Wynikiem jest pięć gotowych plików w `runs/poland/scenarios/`. Wszystkie
korzystają z 63 krawędzi i tych samych 1000 zaplanowanych kontaktów w 50 rundach,
zapisanych w [scenariuszu porównawczym](../../results/openai-1000/scenario.json).
Sieć opisuje założenie eksperymentu. Sondaże mierzyły opinie osób, a nie ich
powiązania społeczne. Jeden agent odpowiada za 5% panelu.

| Definicja | Okres | Podstawa person i porównania |
|---|---|---|
| [Handel w niedziele](sunday-trading.json) | Wrzesień 2016 | Profil oraz ocena projektu zakazu z wyjątkami z tego samego wywiadu CBOS. |
| [Integracja UE](eu-integration.json) | Wiosna 2017 | Profil i wybór jednego z kilku kierunków rozwoju UE z tego samego wywiadu CBOS. Pytanie do modelu mierzy poparcie dla pogłębienia integracji. |
| [Energetyka węglowa](coal.json) | Listopad 2015 | Profil i wybór kierunku polityki energetycznej w perspektywie 20–30 lat z tego samego wywiadu CBOS. |
| [Pobór w czasie pokoju](conscription.json) | 2022 | Profil demograficzny i grupowe wyniki CBOS. |
| [Budowa CPK](cpk.json) | Maj 2024 | Profil z deklarowanym głosem w wyborach 2023 i grupowe wyniki IBRiS. |

[Metoda i źródła trzech paneli CBOS](rds.md) · [Metoda i źródła paneli poboru i CPK](aggregate.md)

Do każdego scenariusza służy tryb `--blind-start`. Model dostaje datowane
pytanie i profil. Przed pierwszym kontaktem zgłasza stanowisko od −1 do +1
lub brak zdania. W trzech panelach CBOS `survey_answer` przechowuje ludzką
odpowiedź do późniejszego porównania. Skala modelu jest nowym pomiarem;
np. wybór Europy wielu prędkości wymaga osobnej interpretacji.

Pierwszy przebieg dotyczy handlu w niedziele. Ustawienia to
`--model gpt-6-luna --reasoning-effort medium --blind-start --stop-after-unchanged 100`.
Do 20 pomiarów początkowych dochodzą dwa wywołania kontrolne i po dwa wywołania
na rozmowę. Daje to najwyżej 2022 wywołania przy pierwszej poprawnej odpowiedzi.
W pierwszym przebiegu limit wynosił 10 USD. Kolejne korzystają z tego samego rejestru Luny
`runs/openai-1000/luna/budget.sqlite`.

W pilotażu handlu porównujemy parami kierunek odpowiedzi przed pierwszą rozmową:
oba warianty „popieram” odpowiadają wynikowi dodatniemu, oba warianty sprzeciwu
ujemnemu, a „trudno powiedzieć” wartości `null`. W tym pytaniu CBOS nie oferował
neutralności; `0` modelu pozostaje osobną kategorią. Dodatkowo porównujemy
początkowy i końcowy rozkład modelu oraz liczymy zmiany dokładnego wyniku.
