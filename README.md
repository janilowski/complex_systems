# Informatyka Systemów Złożonych - Projekt

## Autorzy
- Jan Iłowski
- Marcin Małek

## Temat
Dynamika opinii: modele klasyczne a agenci sterowani dużymi modelami językowymi

## Wstęp
Jak w społeczeństwie powstaje konsensus, a kiedy rozpada się ono na obozy, które
przestają się słuchać? Fizycy od lat badają to prostymi modelami: w modelu Deffuanta agenci
mają opinię jako liczbę od 0 do 1, rozmawiają parami i zbliżają poglądy, ale tylko jeśli różnią
się mniej niż o pewien próg; mały próg daje wiele zamkniętych grup, duży daje zgodę.
Modele komór echa dodają do tego algorytmiczne dobieranie rozmówców. Te modele są
eleganckie, ale ich agenci są karykaturami ludzi. Od 2023 roku można budować agentów,
których „mózgiem” jest duży model językowy: każdy ma osobowość, pamięć i rozmawia z
sąsiadami zdaniami, a nie liczbami. Projekt stawia pytanie badawcze: czy populacja takich
agentów na sieci społecznej odtwarza konsensus, fragmentację i polaryzację znane z modeli
klasycznych, a jeśli nie, to co ją różni? Pierwsze badania pokazują na przykład, że agenci LLM
mają wbudowaną skłonność do dryfu ku poglądom zgodnym z wiedzą naukową, niezależnie
od tego, jak zostali ustawieni. Praca wymaga lokalnego uruchomienia modelu językowego i
uczciwej dyskusji, czego o ludziach wolno, a czego nie wolno wnioskować z takich symulacji.
Cel. Porównać klasyczne modele dynamiki opinii (ograniczonego zaufania, komór echa) z
modelem agentowym, w którym decyzje agentów podejmuje lokalnie uruchomiony model
językowy. 

Pytanie badawcze: czy populacja agentów LLM na sieci społecznej odtwarza znane
zjawiska (konsensus, fragmentacja, polaryzacja) i czym się od nich różni?

## Zakres i kamienie milowe.
1. Modele klasyczne: Deffuanta (próg zaufania ε, parametr zbieżności µ), Hegselmanna i
Krausego oraz model komór echa Baumanna i in. na sieciach ER, WS i z blokową strukturą społeczności; miary: liczba klastrów opinii, wariancja, dwumodalność, korelacja
opinii sąsiadów; diagramy fazowe w funkcji ε i struktury sieci.
2. Agenci LLM: każdy agent ma personę (cechy, początkowe stanowisko) i pamięć; w
każdej rundzie czyta wypowiedzi sąsiadów i formułuje własną, a stanowisko liczbowe
jest odczytywane ze skali; sieć i harmonogram interakcji jak w modelach klasycznych;
model uruchamiany lokalnie (np. przez Ollama, model 7B do 8B) lub przez API;
kontrola losowości (temperatura, ziarna) i kosztu.
3. Porównanie: te same miary dla obu klas modeli; dopasowanie parametrów modelu
Deffuanta do trajektorii agentów LLM; analiza skłonności modelu językowego (np. dryf
ku konsensusowi lub ku stanowiskom zgodnym z wiedzą naukową, opisany przez
Chuanga i in.) i wpływu sformułowania persony na polaryzację.

## Rozszerzenia
Agenci z różnymi modelami językowymi w jednej populacji; interwencje
(moderacja, ekspozycja na odmienne opinie) i ich skutki; aspekty etyczne i ograniczenia
wnioskowania o ludziach na podstawie symulacji z LLM.
Narzędzia i dane. Mesa lub implementacja własna, networkx, Ollama albo vLLM; GPU
zalecane.

## Literatura
- C. Castellano, S. Fortunato, V. Loreto, Statistical physics of social dynamics, Reviews of Modern Physics 81(2), 591–646 (2009). doi:10.1103/RevModPhys.81.591
- G. Deffuant, D. Neau, F. Amblard, G. Weisbuch, Mixing beliefs among interacting agents, Advances in Complex Systems 3, 87–98 (2000). doi:10.1142/S0219525900000078
- R. Hegselmann, U. Krause, Opinion dynamics and bounded confidence: models, analysis and simulation, Journal of Artificial Societies and Social Simulation 5(3), 2 (2002). https://www.jasss.org/5/3/2.html
- F. Baumann, P. Lorenz-Spreen, I. M. Sokolov, M. Starnini, Modeling echo chambers and polarization dynamics in social networks, Physical Review Letters 124(4), 048301 (2020). doi:10.1103/PhysRevLett.124.048301
- J. S. Park, J. O’Brien, C. J. Cai, M. R. Morris, P. Liang, M. S. Bernstein, Generative agents: Interactive simulacra of human behavior, w: Proceedings of the 36th Annual ACM Symposium on User Interface Software and Technology (UIST 2023), s. 1–22. doi:10.1145/3586183.3606763
- C. Gao, X. Lan, N. Li, Y. Yuan, J. Ding, Z. Zhou, F. Xu, Y. Li, Large language models empowered agent-based modeling and simulation: a survey and perspectives, Humanities and Social Sciences Communications 11, 1259 (2024). doi:10.1057/s41599-024-03611-3
- Y.-S. Chuang, A. Goyal, N. Harlalka, S. Suresh, R. Hawkins, S. Yang, D. Shah, J. Hu, T. T. Rogers, Simulating opinion dynamics with networks of LLM-based agents, w: Findings of the Association for Computational Linguistics: NAACL 2024, s. 3326–3346. doi:10.18653/v1/2024.findings-naacl.211

## Kontrakt danych w Pythonie

Instalacja zależności: `uv sync` (Python 3.13+, Pydantic v2).

Modele danych są w `src/opinionlab/schemas.py`, a zapis i odczyt w
`src/opinionlab/storage.py`: JSON dla konfiguracji, JSONL dla zdarzeń,
CSV dla `OpinionSnapshot` i `MetricRow`. Zapis niezmiennych artefaktów tworzy nowe pliki
bez nadpisywania istniejących. Katalog docelowy musi już istnieć.

`validate_snapshots(snapshots, scenario, manifest)` sprawdza unikalność
obserwacji, ich zakres i kompletność zakończonego przebiegu.
`scenario_hash(scenario)` oblicza SHA-256 bez pola `scenario_id`, aby
uniknąć zależności skrótu od samego siebie. Ten skrót służy także jako
`scenario_id`. `content_hash(config.model_dump(mode="json"))` daje hash
konfiguracji modelu, a `prompt_hash(text)` hash dokładnej treści promptu.

Manifest tworzymy przez `create_immutable_json`, a jego status zmieniamy przez
`update_manifest`. Funkcja `write_json_atomic` zapisuje JSON przez plik tymczasowy.
Zdarzenia i wywołania LLM zapisujemy od razu przez `append_jsonl`.
Przy zakończeniu `update_manifest` wymaga scenariusza, kompletnych snapshotów
i dziennika `events.jsonl`. Zgodność kontaktów z harmonogramem jest wymagana
dla `matched_exposure`; `native_dynamics` zapisuje własne kontakty.
`AgentSpec.initial_raw` zachowuje ciągły stan początkowy modeli klasycznych.
Scenariusz bez kontaktów ma `exposures_per_sweep=0` i pusty harmonogram.

`recover_jsonl(path, model)` odczytuje zatwierdzone rekordy i usuwa ostatnią
linię bez znaku końca linii. Nie pomija uszkodzonych zatwierdzonych rekordów.
Funkcje zakładają jeden proces zapisujący dany przebieg. Samo odzyskanie
rekordów nie odtwarza stanu agentów ani pamięci LLM.

[Analiza zapisanych trajektorii](docs/DESIGN.md#analiza-zapisanego-przebiegu-4)
oblicza miary i klasyfikuje wynik przebiegu klasycznego lub LLM.

## Prototyp modeli klasycznych (#3)

Deffuant, synchroniczny HK i Baumann activity-driven: [uruchomienie i założenia](docs/CLASSICAL.md).
Małe przebiegi CPU, bez LLM; wspólny protokół danych `opinionlab`.

![Pilotaż: trajektorie opinii 20 agentów](docs/pilot.png)

## Symulacja agentów LLM (#5)

Scenariusz [llm-smoke.json](scenarios/llm-smoke.json) obejmuje pięć person i dziesięć rozmów.
W [pilotażu porównawczym](scenarios/llm-classical.json) 20 agentów rozmawia w tych samych
200 parach co w modelu klasycznym. Kierunek każdego kontaktu losujemy raz z ziarna interakcji.
Obie temperatury korzystają z tego samego zapisanego harmonogramu.
Wykresy w [archiwum](docs/legacy) pochodzą sprzed korekty. W tamtym harmonogramie
czterech agentów nigdy nie otrzymało wiadomości, więc zachowało swoje rozbieżne opinie.

### Wyniki dla dwóch temperatur

Na M1 Max (Metal) uruchomiliśmy Qwen3.5 9B Q4_K_M raz dla każdej temperatury, z tym samym
harmonogramem i ziarnem generowania 0. Kolumny od −2 do +2 podają liczbę agentów według
deklarowanego stanowiska wobec pracy zdalnej, od silnego sprzeciwu do silnego poparcia.

| Temperatura | −2 | −1 | 0 | +1 | +2 | Rozmowy ze zmianą opinii | Czas | Pliki |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Stan początkowy | 3 | 8 | 4 | 2 | 3 | | | |
| 0,0 | 3 | 4 | 2 | 3 | 8 | 6 z 200 | 27 min 06 s | [Wykres](results/llm-pilot/temp-0.0.png) · [Dane](results/llm-pilot/temp-0.0.tar.gz) |
| 0,8 | 11 | 1 | 3 | 0 | 5 | 14 z 200 | 27 min 39 s | [Wykres](results/llm-pilot/temp-0.8.png) · [Dane](results/llm-pilot/temp-0.8.tar.gz) |

Ostatnia zmiana nastąpiła w rozmowie 26 przy temperaturze 0,0 i w rozmowie 150 przy 0,8.
Oba przebiegi objęły wszystkie 200 rozmów. Przy 0,8 jedna odpowiedź wymagała ponowienia.
Ocena wpływu temperatury wymaga powtórzeń na innych ziarnach.

Archiwa zawierają scenariusz, prompty, pełny dziennik wywołań, wypowiedzi, trajektorie i koszt.
Ścieżki do modelu w publicznym pliku `runtime.json` są względne wobec katalogu projektu.
Poniższe polecenia odtwarzają wyniki dla temperatury 0,8 z zapisanego dziennika.

```sh
mkdir -p runs
tar -xzf results/llm-pilot/temp-0.8.tar.gz -C runs
uv run --locked --group llm python -m opinionlab.llm rebuild runs/temp-0.8 runs/replay-0.8
uv run --locked --group plot python -m opinionlab.analysis.plots runs/replay-0.8 runs/replay-0.8.png
```

### Uruchomienie przez OpenAI API

Zapisz `OPENAI_API_KEY` w lokalnym pliku `.env`. Oba modele korzystają z tych samych
person, promptów, harmonogramu i formatu wyników co lokalny Qwen.

```sh
uv run --locked --group llm --env-file .env python -m opinionlab.llm openai \
  scenarios/llm-smoke.json --model gpt-6-luna --reasoning-effort medium
```

Dla Sol podaj `--model gpt-6.2-sol`. Próba obejmuje 10 rozmów i dwa wywołania
kontrolne, czyli 22 płatne wywołania przy pierwszej poprawnej odpowiedzi.
Każda próba trafia do `attempts.jsonl`, a sumy tokenów do `cost.json`.
Można podać inny model obsługujący Chat Completions i Structured Outputs.
Parametr `--reasoning-effort` jest opcjonalny.
`--max-output-tokens` (domyślnie 1024) obejmuje rozumowanie i tekst jednej odpowiedzi.

`--workers 4` pozwala prowadzić do czterech kolejnych rozmów jednocześnie, jeśli
żaden uczestnik się nie powtarza. Domyślna wartość to 1. Rozmowy zachowują kolejność
zapisu i historię każdego agenta. Następna runda zaczyna się po sprawdzeniu warunku
zatrzymania. Każde równoczesne wywołanie wymaga osobnej rezerwy w budżecie.
Po błędzie dziennik prób i koszt obejmują też rozpoczęte rozmowy z tej samej grupy,
a dziennik zdarzeń kończy się przed pierwszą nieudaną rozmową w harmonogramie.
Przeplatane próby można analizować po identyfikatorze rozmowy. Automatyczne
wznowienie po wyczerpaniu budżetu wymaga szeregowej kolejności prób.

W dłuższych przebiegach LLM opcja `--stop-after-unchanged 100` kończy symulację
na końcu rundy, jeśli przez ostatnie 100 rozmów nikt nie zmienił stanowiska ani
jego siły. Każdy agent musi w tym czasie być słuchaczem. Jeśli nadal są zwolennicy
i przeciwnicy, muszą też odbyć się rozmowy między nimi w obu kierunkach.
Manifest zapisuje numer ostatniej rundy w `stopped_after_sweep`, gdy przebieg kończy się wcześniej.

### Rozmowa przez argumenty

`--prompts prompts/arguments --unique-sentences` prosi nadawcę o uzasadnienie
jednego konkretnego skutku, a słuchacza o ocenę argumentu z perspektywy własnej
sytuacji. Nadawca przekazuje ocenę liczbową prywatnie. Wykonawca sprawdza,
czy agent powtórzył całe zdanie w bieżącej wypowiedzi lub którejkolwiek swojej
wcześniejszej rozmowie, również w drugiej roli. Powtórzenie zużywa jedną
z trzech prób odpowiedzi. Parafrazy są dozwolone.

### Ślepy start

Dodaj `--blind-start` do `openai` lub `run`. Przed pierwszą rozmową każdy agent
osobno dostaje profil i pytanie. To jedno dodatkowe wywołanie na agenta przy
pierwszej poprawnej odpowiedzi. Wynik trafia do rundy 0 i do `messages.jsonl`
jako `initial`. W tym trybie można pominąć `initial_opinion`, `initial_bin`
i `initial_norm`. Oryginalną odpowiedź respondenta, również „trudno powiedzieć”,
można zapisać osobno w polu `survey_answer`. Model jej nie widzi. Pominięcie
tego pola oznacza brak danych o odpowiedzi. Sam profil też powinien być wolny
od podpowiedzi.

Agent podaje `opinion.score` od −1 do +1 z krokiem 0,01. `0.56` oznacza
poparcie dla tezy, `0` świadomą neutralność, a `null` brak zdania.
Dokładny wynik jest w `snapshots.csv` (`opinion_norm`) i `trajectory.csv` (`score`).
Puste pole oznacza brak zdania. Analiza podaje osobno udział niezdecydowanych,
a średnią i wariancję liczy wśród osób z określoną opinią. Ten wariant analizy
pomija klasyfikację końcową opartą na pięciu kategoriach. Reguła zatrzymania
uwzględnia zmianę nawet o 0,01 oraz przejścia między brakiem zdania a liczbą.

### Uruchomienie lokalne

1. Zainstaluj zależności przez `uv sync --locked --group llm --group plot`.
   Pobierz [llama.cpp b12631](https://github.com/ggml-org/llama.cpp/releases/tag/b12631)
   dla swojej platformy i dodaj katalog z `llama-server` do `PATH`.
   Suma SHA-256 archiwum `llama-b12631-bin-macos-arm64.tar.gz` to
   `8de65a20e743b27405f05e6f89c636b879fd040fdd2c9abd4730fc0632ca49a5`.
2. Pobierz [Qwen3.5 9B Q4_K_M](https://ollama.com/library/qwen3.5:9b) przez
   `ollama pull qwen3.5:9b` lub wskaż ten sam plik GGUF. Symulator sprawdza sumę SHA-256 modelu.
3. Uruchom serwer w pierwszym terminalu. Wstaw nazwę urządzenia z `llama-server --list-devices`
   (np. `CUDA0` dla kompilacji NVIDIA z CUDA) lub `none` dla CPU. Dla mniejszej karty
   można ograniczyć liczbę warstw na GPU przez `--gpu-layers`. Przy zmianie ustawień
   wybierz inną nazwę pliku zamiast `runs/runtime.json`.

   ```sh
   qwen_sha=02d45dc1cf451ba2475ac33b301c2dd8f985abe4c182ce04a1f2f5bf0260278d
   QWEN_GGUF="$HOME/.ollama/models/blobs/sha256-$qwen_sha"
   llama-server --list-devices
   mkdir -p runs
   uv run --locked --group llm python -m opinionlab.llm serve "$QWEN_GGUF" \
     configs/llm-qwen3.5.json runs/runtime.json --device NAZWA_URZĄDZENIA --context-size 16384
   ```

4. W drugim terminalu wykonaj próbę pięciu agentów. CLI wypisze katalog wyników.

   ```sh
   uv run --locked --group llm python -m opinionlab.llm run \
     scenarios/llm-smoke.json runs/runtime.json --temperature 0.0
   ```

   Aby powtórzyć pilotaż porównawczy, użyj tych samych ustawień serwera dla obu temperatur.

   ```sh
   for temp in 0.0 0.8; do
     uv run --locked --group llm python -m opinionlab.llm run \
       scenarios/llm-classical.json runs/runtime.json --temperature "$temp" || break
   done
   ```

5. Ukończona próba pięciu agentów zawiera 10 zdarzeń, 20 wypowiedzi, 30 obserwacji
   po rundach i 55 po kontaktach (w tym stan początkowy). Plik `cost.json` podaje czas,
   próby i tokeny. Próbkę tekstów do oceny zapisujemy w `review_sample.jsonl`.

   ```sh
   run_dir=runs/ID_Z_WYJŚCIA_CLI
   uv run --locked --group plot python -m opinionlab.analysis.plots "$run_dir" "$run_dir/trajectories.png"
   uv run --locked --group llm python -m opinionlab.llm rebuild "$run_dir" "${run_dir}-replayed"
   ```

   Po przerwaniu symulacji uruchom `rebuild` po zatrzymaniu procesu.
   Odzyskiwanie usuwa niedokończoną ostatnią linię dziennika.

### Zweryfikowany przebieg

Qwen3.5 9B Q4_K_M z lokalnego magazynu Ollamy, llama.cpp `b12631`, Apple M1
z 16 GB RAM i Metal. Przy temperaturze 0,0 uzyskano wszystkie 10 wymian,
20 wypowiedzi i pełne trajektorie. Przebieg wraz z próbą wstępną trwał około
255 s i objął 22 wywołania, 10 670 tokenów wejścia i 1 643 tokeny wyjścia.
Odtworzenie z dziennika dało identyczne pliki trajektorii i aktualizacji.
W ręcznej próbce kierunek zgadzał się z treścią we wszystkich 10 wypowiedziach.
Siłę `2` trudno było potwierdzić na podstawie ośmiu krótkich wypowiedzi.
