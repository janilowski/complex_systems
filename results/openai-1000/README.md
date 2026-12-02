# Luna i Sol na wspólnym scenariuszu

Oba modele ukończyły po 1000 rozmów. Luna zmieniła deklarowaną opinię
odbiorcy w trzech rozmowach, po raz ostatni w kontakcie 52. Sol we wszystkich
rozmowach zachował przypisane stanowisko odbiorcy.

| Model | Zmiany opinii | Liczba agentów w kategoriach −2, −1, 0, +1, +2 | Klasyfikacja końcowa | Tokeny wejścia / wyjścia | Koszt API (USD) | Pliki |
|---|---:|---|---|---:|---:|---|
| Luna | 3 | 3, 8, 1, 4, 4 | stabilna polaryzacja | 9 996 972 / 126 565 | 1,309856 | [Archiwum](luna.tar.gz) · [Wykres](luna.png) · [Miary](luna-metrics.csv) · [Klasyfikacja](luna-summary.json) |
| Sol | 0 | 3, 8, 4, 2, 3 | stabilna fragmentacja | 9 963 048 / 130 459 | 25,998569 | [Archiwum](sol.tar.gz) · [Wykres](sol.png) · [Miary](sol-metrics.csv) · [Klasyfikacja](sol-summary.json) |

Na początku liczebności wynosiły 3, 8, 4, 2 i 3. Obie klasyfikacje końcowe
utrzymały się we wszystkich wariantach progów zdefiniowanych w `opinion-v1`.
Koszty obliczono z użycia raportowanego przez API, z uwzględnieniem odczytów
i zapisów pamięci podręcznej. Razem wyniosły 27,31 USD.

## Protokół

Porównujemy po jednej trajektorii `gpt-6-luna` i `gpt-6.2-sol` dla tezy
o pracy zdalnej. Zachowujemy 20 agentów, ich persony, początkowe opinie,
63 krawędzie oraz pierwsze 200 kontaktów z lokalnego pilotażu Qwena.
Harmonogram wydłużamy do 50 rund po 20 kontaktów. Oba modele dostają
ten sam [scenariusz](scenario.json) i pełną historię rozmów danego agenta.

Każdy przebieg obejmuje dwa wywołania kontrolne oraz po dwie odpowiedzi
na kontakt. Ustawiamy niski wysiłek rozumowania i limit 1024 tokenów
wyjścia na odpowiedź. Limit wydatków wynosi 10 USD dla Luny i 30 USD
dla Sol, łącznie z próbami kontrolnymi i ponowieniami.

Miarą końcową jest klasyfikacja `opinion-v1` ze stabilnością i analizą
wrażliwości progów. Dwie trajektorie opisują ten jeden scenariusz.

## Odczyt i analiza bez wywołań API

```sh
mkdir -p runs/analiza-openai
tar -xzf results/openai-1000/sol.tar.gz -C runs/analiza-openai
uv run --locked python -m opinionlab.analysis runs/analiza-openai/sol runs/analiza-openai/miary-sol.csv
```

W obu archiwach odtworzenie dziennika dało identyczne trajektorie,
aktualizacje i obserwacje. Każdy model wykonał 2002 płatne wywołania.
Przed odpowiedzią odbiorcy w kontakcie 985 rezerwa dla Sol przekroczyłaby
limit 30 USD. Program zatrzymał żądanie przed wysłaniem. Po weryfikacji
prefiksu wznowiono przebieg z tym samym rejestrem wydatków. Ostatnie
31 odpowiedzi uzyskano przy wyłączonym zapisie pamięci podręcznej.
`continuation.json` zawiera identyfikatory obu wykonań i ich rozliczenie.

## Odtworzenie konfiguracji

Polecenia korzystają z klucza `OPENAI_API_KEY` w `.env` i katalogu głównego projektu.

```sh
uv run --locked --group llm --env-file .env python -m opinionlab.llm openai \
  results/openai-1000/scenario.json --model gpt-6-luna --reasoning-effort low \
  --runs runs/openai-1000/luna --budget-usd 10 --budget-ledger runs/openai-1000/luna/budget.sqlite

uv run --locked --group llm --env-file .env python -m opinionlab.llm openai \
  results/openai-1000/scenario.json --model gpt-6.2-sol --reasoning-effort low \
  --runs runs/openai-1000/sol --budget-usd 30 --budget-ledger runs/openai-1000/sol/budget.sqlite
```

Komendy rozpoczynają płatne przebiegi. Limit obejmuje wszystkie wywołania
danego modelu korzystające z tego samego pliku SQLite. Przed każdym żądaniem
program rezerwuje koszt maksymalnego wejścia modelu i 1024 tokenów wyjścia.
Po odpowiedzi rozlicza tokeny według taryfy standardowej. Przy nieznanym
zużyciu zachowuje rezerwę. Kwota w rejestrze wyznacza górną granicę kosztu API.
