# Parametry i kontrakt eksperymentu

## 1. Cel i założenia

Porównujemy dynamikę opinii w modelach Deffuanta, Hegselmanna–Krausego (HK), Baumanna i w grupie agentów LLM. Sprawdzamy, kiedy pojawia się konsensus, polaryzacja lub podział na kilka grup.

Modele korzystają ze wspólnego scenariusza: tych samych agentów, opinii początkowych, sieci, tematu i harmonogramu kontaktów. Różnią się sposobem aktualizacji opinii. Wyniki zapisujemy w jednym formacie i analizujemy wspólnym zestawem metryk.

Scenariusz nie zawiera parametrów konkretnego modelu. Konfigurację modelu i dane jego wykonania zapisujemy osobno.

## 2. Modele

| Model    | Przyjęta koncepcja                                                                                                                                           |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Deffuant | Dwie osoby zbliżają opinie, jeśli różnica między nimi jest mniejsza od progu ufności.                                                                        |
| HK       | Agent uśrednia własną opinię i opinie zgodnych z nim sąsiadów. Wszyscy aktualizują stan na podstawie danych sprzed rundy.                                    |
| Baumann  | Opinie zmieniają się pod wpływem otoczenia. Siła wpływu, kontrowersyjność tematu i preferowanie podobnych osób mogą prowadzić do radykalizacji i komór echa. |
| LLM      | Nadawca tworzy wypowiedź, a odbiorca reaguje na nią, uwzględniając swoją personę i pamięć.                                                                   |

Rozróżniamy dwa tryby wykonania:

- **Wspólne ekspozycje (matched_exposure):** modele dostają ten sam zapisany harmonogram. To podstawowy tryb porównania.
- **Dynamika własna (native_dynamics):** model działa zgodnie ze swoim oryginalnym mechanizmem. Te wyniki analizujemy osobno.

W trybie wspólnych ekspozycji Deffuant aktualizuje tylko odbiorcę. HK zbiera kontakty z całej rundy i wykonuje jedną aktualizację na agenta, licząc każdego nadawcę raz. Baumann korzysta z kontaktów danej rundy i zapisanej liczby kroków całkowania.

Oryginalny Baumann ma sieć zmienną w czasie. Wariant ograniczony do stałej sieci scenariusza oznaczamy osobno i nie traktujemy go jako reprodukcji oryginału.

## 3. Parametry scenariusza

### Populacja i czas

| Parametr                | Próba techniczna (smoke)            | Eksperyment główny (main)                       |
| ----------------------- | ----------------------------------- | ----------------------------------------------- |
| Liczba agentów          | 10                                  | 20                                              |
| Liczba rund             | 10                                  | 50                                              |
| Kontakty na rundę       | 10                                  | 20                                              |
| Łączna liczba kontaktów | 100                                 | 1000                                            |
| Zapis stanu             | Przed symulacją i po każdej rundzie | Przed symulacją i po każdej rundzie             |
| Powtórzenia             | 1–3                                 | Pilotaż: 10 na warunek, docelowo co najmniej 20 |

Runda, nazywana też sweep, oznacza blok zaplanowanych kontaktów. Nie oznacza, że każdy agent dostał wiadomość. Liczbę kontaktów i aktualizacji zapisujemy dla każdego agenta osobno.

Symulacja trwa ustaloną liczbę rund, również po osiągnięciu konsensusu. Długość 50 rund sprawdzamy w pilotażu. Jeśli jest za krótka, wydłużamy ją jednakowo dla porównywanych modeli.

### Skala opinii

| Kategoria | Wartość znormalizowana | Znaczenie            |
| --------- | ---------------------- | -------------------- |
| -2        | -1,0                   | Zdecydowanie przeciw |
| -1        | -0,5                   | Raczej przeciw       |
| 0         | 0,0                    | Neutralnie           |
| 1         | 0,5                    | Raczej za            |
| 2         | 1,0                    | Zdecydowanie za      |

Wartości dodatnie zawsze oznaczają poparcie dla zapisanego twierdzenia.

Przechowujemy opinię surową, kategorię i wartość znormalizowaną. Dynamika modeli klasycznych korzysta z opinii surowych, a wspólne metryki z wartości znormalizowanych. Surowych opinii Baumanna nie ograniczamy do wspólnej skali.

Progi przypisania kategorii to -0,75, -0,25, 0,25 i 0,75. Wartość równa progowi trafia do wyższej kategorii. Wersję tych progów zapisujemy z eksperymentem.

### Tematy

| Temat | Twierdzenie                                                                                      | Rodzaj         |
| ----- | ------------------------------------------------------------------------------------------------ | -------------- |
| T01   | Działalność człowieka istotnie przyczynia się do współczesnego globalnego ocieplenia.            | Faktograficzny |
| T02   | Praca zdalna powinna być domyślną formą pracy tam, gdzie obowiązki pozwalają na jej wykonywanie. | Normatywny     |

Dla tematu zapisujemy język, znaczenie obu stron skali i wersję sformułowania. Dla tematu faktograficznego można zapisać prawdziwość twierdzenia. Nie wpływa ona na klasyfikację konsensusu i polaryzacji.

### Opinie początkowe

Liczebności dla 20 agentów podajemy w kolejności od kategorii -2 do 2.

| Wariant   | Liczebności     |
| --------- | --------------- |
| balanced  | 4, 4, 4, 4, 4   |
| polarized | 10, 0, 0, 0, 10 |
| skewed    | 16, 0, 0, 0, 4  |
| neutral   | 0, 0, 20, 0, 0  |

Wariant skewed wykonujemy też z odwróconymi znakami. Opinie przypisujemy losowo, niezależnie od bloków sieci SBM. Przypisanie opinii zgodnie z blokami jest osobnym wariantem block_aligned.

### Sieci

Sieci są nieskierowane, bez pętli i powtarzających się krawędzi. Dla 20 agentów przyjmujemy średnio około sześciu sąsiadów.

| Sieć                         | Parametry dla eksperymentu głównego                                                        |
| ---------------------------- | ------------------------------------------------------------------------------------------ |
| Erdős–Rényi (ER)             | Prawdopodobieństwo krawędzi około 0,316                                                    |
| Watts–Strogatz (WS)          | Sześciu początkowych sąsiadów, prawdopodobieństwo przepięcia 0,1                           |
| Stochastic Block Model (SBM) | Dwa bloki po 10 osób, prawdopodobieństwo krawędzi wewnątrz bloku 0,55, między blokami 0,10 |

Odbiorcę losujemy spośród osób mających sąsiadów, a nadawcę spośród jego sąsiadów. Izolowanym agentom nie tworzymy fikcyjnych kontaktów. Harmonogram zapisujemy przed symulacją i nie zmieniamy go na podstawie opinii.

Osobne ziarna losowości dotyczą sieci, przypisania opinii, harmonogramu i generowania odpowiedzi LLM.

## 4. Parametry modeli

| Model    | Parametry                                                                                                                                                                                  |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Deffuant | Próg ufności: 0,3; 0,6; 1,1; 1,6; 2,1. Współczynnik kompromisu: 0,2 lub 0,4.                                                                                                               |
| HK       | Te same progi ufności co w modelu Deffuanta. Aktualizacja synchroniczna.                                                                                                                   |
| Baumann  | Siła wpływu, kontrowersyjność i homofilia. Dodatkowo zapisujemy aktywność agentów, liczbę tworzonych kontaktów, wzajemność, krok i liczbę kroków całkowania. Wartości ustalimy w pilotażu. |
| LLM      | Temperatura 0,0 lub 0,7, dodatkowo można sprawdzić 1,0. Zapisujemy model, dostawcę, wersję i obsługiwane parametry generowania.                                                            |

Próg ufności musi być dodatni, a współczynnik kompromisu mieścić się od 0 do 0,5. Parametry walidujemy osobno dla każdej rodziny modeli.

Temperatury LLM nie traktujemy jako odpowiednika parametrów modeli klasycznych.

## 5. Kontrakt danych w Pythonie

### Formaty i organizacja

Dane walidujemy przez Pydantic v2. Zależności projektu obsługujemy przez uv.

| Dane                                                  | Format |
| ----------------------------------------------------- | ------ |
| Konfiguracja, scenariusz, agenci i metadane przebiegu | JSON   |
| Krawędzie i harmonogram kontaktów                     | CSV    |
| Zdarzenia, wypowiedzi i wywołania LLM                 | JSONL  |
| Trajektorie opinii i metryki                          | CSV    |
| Podsumowanie przebiegu i sumy kontrolne               | JSON   |

Konfiguracje, scenariusze, prompty i wyniki mają osobne katalogi. Każdy scenariusz i przebieg ma własny identyfikator. Scenariusz i gotowe wyniki są niezmienne. Manifest aktualizujemy atomowo, a zdarzenia i wywołania LLM dopisujemy pojedynczo na bieżąco, z synchronizacją na dysk. Status ukończony wymaga kompletnych snapshotów i poprawnych zdarzeń. Zgodność zdarzeń z harmonogramem sprawdzamy dla `matched_exposure`; dynamika własna zapisuje rzeczywiste kontakty. Przed wznowieniem odczytujemy zatwierdzone rekordy dziennika i usuwamy ewentualną niedokończoną ostatnią linię. Odtworzenie stanu agentów należy do silnika symulacji.

### Podstawowe rekordy

| Rekord              | Zawartość                                                                                                                                          |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Scenariusz          | Wersja schematu, temat, agenci, opinie początkowe, sieć, harmonogram, liczba rund, polityka kontaktów i ziarna losowości.                          |
| Agent               | Identyfikator, persona, opinia początkowa i ewentualna przynależność do bloku sieci.                                                               |
| Konfiguracja modelu | Rodzina i wariant modelu, tryb wykonania, parametry i wersja implementacji.                                                                        |
| Manifest przebiegu  | Identyfikatory scenariusza, przebiegu, powtórzenia i uruchomienia procesu; konfiguracja modelu, status, czas wykonania, wersje środowiska i hashe. |
| Zdarzenie kontaktu  | Nadawca, odbiorca, runda, stan przed i po, dostarczenie wiadomości, wykonanie aktualizacji, zmiana opinii oraz ewentualny błąd.                    |
| Aktualizacja agenta | Stan przed i po, reguła aktualizacji oraz kontakty, które do niej doprowadziły. Aktualizacje zbiorcze HK zapisujemy osobno od kontaktów.           |
| Snapshot            | Stan jednego agenta w punkcie pomiarowym: trzy reprezentacje opinii, metoda pomiaru, ostatnia aktualizacja i liczniki kontaktów oraz zmian.        |
| Wiadomość LLM       | Tekst wypowiedzi, reakcji lub podsumowania pamięci; autor, zdarzenie, deklarowana opinia i wynik klasyfikacji.                                     |
| Wywołanie LLM       | Model, parametry generowania, dokładny prompt i odpowiedź, numer próby, informacja o jej przyjęciu, czas, tokeny i błędy.                          |
| Metryka             | Przebieg, scenariusz, runda, nazwa i wartość metryki, wersja definicji, zakres, jednostka i liczba poprawnych obserwacji.                          |

Zastosowanie reguły aktualizacji i faktyczna zmiana opinii to osobne informacje. Agent może otrzymać wiadomość i zaktualizować pamięć, zachowując tę samą kategorię.

### Spójność danych

Sprawdzamy liczbę agentów, unikalność identyfikatorów, zakresy numerów węzłów oraz brak pętli i powtórzonych krawędzi. Kontakty muszą należeć do zapisanej sieci. Rundy i zdarzenia muszą być uporządkowane, a liczba kontaktów zgodna z polityką scenariusza.

Kategoria opinii musi odpowiadać wartości znormalizowanej. Dla każdego agenta zapisujemy stan początkowy i stan po każdej rundzie. Dla 20 agentów i 50 rund daje to 1020 snapshotów. Połączenie przebiegu, rundy i agenta jest unikalne.

Jeśli agent nie dostał wiadomości, przenosimy poprzednią obserwację. Nie traktujemy tego jako nowego pomiaru. Błędu API lub klasyfikacji nie zastępujemy opinią neutralną. Niepełny przebieg oznaczamy jako nieudany albo przerwany i wykluczamy z podstawowej analizy.

### Identyfikacja i odtwarzanie

Identyfikator scenariusza wyznaczamy ze skrótu SHA-256 jego zapisanej zawartości, z pominięciem samego identyfikatora. Używamy JSON ze stałą kolejnością kluczy. Osobno zapisujemy hashe konfiguracji modelu i dokładnych treści promptów.

Każde wykonanie ma nowy identyfikator przebiegu. Zapisujemy wersję kodu, Pythona, bibliotek, schematów i metryk. Odtwarzanie LLM korzysta z zapisanych odpowiedzi. Sama nazwa modelu i ziarno nie gwarantują powtórzenia odpowiedzi API.

## 6. Przebieg eksperymentu LLM

Agent ma personę, przypisaną opinię i pamięć. Nadawca generuje wypowiedź, odbiorca zapisuje ją w historii i odpowiada. Następnie mierzymy opinię odbiorcy. Samo wygenerowanie wypowiedzi nie zmienia stanu nadawcy.

Prompt zawiera temat, znaczenie skali, personę, opinię początkową i zasady odpowiedzi. Nie wymusza konsensusu ani utrzymania poglądu. Dostęp do informacji ograniczamy do historii symulacji, choć model nadal ma wiedzę z treningu.

W podstawowym wariancie pamięć przechowuje ostatnie 20 zdarzeń, bez własnych wiadomości. Pamięć refleksyjna jest osobnym rozszerzeniem.

Opinię mierzymy stałym, wcześniej sprawdzonym klasyfikatorem reakcji. Deklarację agenta zapisujemy osobno. Jeśli używamy wyłącznie deklaracji, oznaczamy tę metodę w danych i analizujemy ją oddzielnie. Zapisujemy też zgodność opinii zadanej z opinią wyrażoną w początkowym pomiarze kontrolnym.

Porównujemy brak persony, zróżnicowane persony oraz słabą i silną skłonność do potwierdzania własnych poglądów. Zmieniamy jeden czynnik naraz. Warunki kontrolne obejmują brak interakcji, brak persony, brak pamięci i neutralny prompt. W kontroli bez interakcji nadal okresowo mierzymy opinię.

## 7. Metryki i ocena wyniku

Metryki liczymy wspólnym modułem po zakończeniu przebiegu, na podstawie zapisanych obserwacji i zdarzeń.

| Grupa           | Co mierzymy                                                                                                                                 |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Rozkład opinii  | Średnia, populacyjne odchylenie standardowe i wariancja, rozpiętość, średnia siła stanowisk, udziały kategorii i liczba zajętych kategorii. |
| Zróżnicowanie   | Entropia znormalizowana do zakresu od 0 do 1.                                                                                               |
| Polaryzacja     | Liczebność obu przeciwnych obozów i odległość ich średnich opinii. Brak jednego obozu daje zerowy indeks.                                   |
| Fragmentacja    | Liczba kategorii obejmujących co najmniej 10% agentów. Nie utożsamiamy jej z liczbą klastrów opinii ciągłych.                               |
| Zmiany w czasie | Wielkość zmian, udział zmieniających kategorię, bezpośrednie zmiany strony sporu, zmiana rozkładu i dryf względem początku.                 |
| Komory echa     | Podobieństwo opinii sąsiadów, korelacja na krawędziach i udziały krawędzi oraz kontaktów między obozami.                                    |

Miary sieci liczymy na grafie, a miary ekspozycji na rzeczywistych kontaktach. Wartości niedefiniowalne zapisujemy jako brak danych. Dla porównania z Chuang i in. dodatkowo zapisujemy średnią oraz próbne odchylenie standardowe na skali od -2 do 2.

Stabilność przyjmujemy po pięciu kolejnych rundach ze średnią bezwzględną zmianą opinii nie większą niż 0,025 i zmianą rozkładu, mierzoną odległością TV, nie większą niż 0,05. To robocze progi projektu.

| Wynik                 | Przyjęte kryterium                                                                                                                                      |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Konsensus             | Wszyscy mają tę samą kategorię.                                                                                                                         |
| Bliski konsensus      | Co najmniej 90% ma tę samą kategorię, a wszystkie opinie mieszczą się w dwóch sąsiednich kategoriach.                                                   |
| Polaryzacja           | Każdy z przeciwnych obozów obejmuje co najmniej 20% agentów, neutralni najwyżej 10%, a średnie obozów dzieli co najmniej 1 punkt skali znormalizowanej. |
| Fragmentacja          | Co najmniej trzy istotne kategorie, brak polaryzacji i potwierdzona stabilność.                                                                         |
| Dwie grupy niepolarne | Dwie istotne kategorie, brak polaryzacji i potwierdzona stabilność.                                                                                     |
| Pozostałe             | Rozkład niespełniający powyższych kryteriów.                                                                                                            |

Kryteria sprawdzamy w kolejności z tabeli. Wzorzec końcowego rozkładu i jego stabilność zapisujemy osobno. Rozróżniamy konsensus neutralny i skrajny.

## 8. Plan analizy

Zaczynamy od prób technicznych na ER, WS i SBM oraz sprawdzenia zapisu i odtwarzania danych. Następnie wykonujemy modele klasyczne, z co najmniej 30 powtórzeniami na warunek.

Pilotaż LLM obejmuje jeden temat, rozkład balanced, trzy topologie i po trzy scenariusze na topologię. Temperaturę i pamięć utrzymujemy stałe. Po pomiarze kosztu rozszerzamy eksperyment o kolejne temperatury, persony, rozkłady i tematy.

Wyniki pokazujemy jako trajektorie agentów, przebieg średniej i polaryzacji, histogramy końcowe oraz diagramy fazowe. Na diagramach podajemy udział poprawnych przebiegów kończących się danym stanem.

Modele porównujemy parami na wspólnych scenariuszach. Raportujemy średnie i 95-procentowe przedziały ufności, uwzględniając grupowanie powtórzeń według scenariusza.

Dodatkowo dopasowujemy próg ufności i współczynnik kompromisu Deffuanta do trajektorii LLM. Dopasowanie i ocenę wykonujemy na osobnych scenariuszach. Podobna trajektoria nie oznacza, że oba modele mają ten sam mechanizm.

# Agentic opinion-sharing model — issue #5

## Purpose and scope

Implement a local, reproducible simulation of agents with distinct personas, initial opinions, and individual memories. Agents exchange natural-language messages along a recorded network schedule and directly report typed opinions. The deliverable for issue #5 is a small runnable scenario, complete interaction records and opinion trajectories, and instructions for running it on another computer.

This design follows [TASK.md](TASK.md) and the [project overview](../README.md), with the user's explicit clarification taking precedence: **use llama.cpp and a LangChain agent, and obtain opinion and strength directly from structured model responses**. Ollama integration and independent text-to-opinion classification in the original task are superseded. Do not introduce a classifier, infer scores from prose, or calculate a replacement opinion when a response is invalid. Manual inspection of text/field consistency remains in scope.

This is a behavioral replication of the reference interaction model, adapted to new tooling and direct structured self-reporting. It is not an exact replication of the paper's measurements or numerical results. Aggregate measures, final calculations, normalization for comparison with classical models, parameter fitting, plots, and conclusions about consensus or polarization belong to another issue.

## Evidence from the reference repository

The copied repository contains research scripts and prompt assets, not an application package with a reusable simulation interface. At the time of inspection the destination repository has no implementation outside `examples/`; the package structure below is a proposal.

| Source                                                                                                                                         | Architectural role and behavior                                                                                                                                                                                                                         |
| ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Paper, §2.1–2.2 and Algorithm 1](../examples/llm-agent-opinion-dynamics-main/paper.md)                                                        | Select two distinct agents per step. One writes a tweet; the other reads it and reports an opinion. Both remember their own participation.                                                                                                              |
| [opinion_dynamics_v2.py](../examples/llm-agent-opinion-dynamics-main/scripts/opinion_dynamics_v2.py), `Agent`, `main`                          | Representative cumulative-memory implementation: persona CSV → agent objects → pair selection → speaker message → listener response → memory updates → output files. Uses LangChain `ConversationChain` and `ConversationBufferMemory` with ChatOpenAI. |
| Same file, `produce_tweet`, `receive_tweet`, `add_to_memory`                                                                                   | Prompt selection depends on the agent's previous action (`none`, `write`, `read`). Six memory transitions describe what the agent wrote or read and its response. Counts support chronological wording.                                                 |
| [Prompt assets](../examples/llm-agent-opinion-dynamics-main/prompts/opinion_dynamics/Flache_2017) and paper Appendices B–H                     | Personas, initial beliefs, topic/framing, closed-world instructions, optional confirmation bias, and action-specific wording. Prompt-directory names encode experimental conditions.                                                                    |
| [opinion_dynamics_reflection.py](../examples/llm-agent-opinion-dynamics-main/scripts/opinion_dynamics_reflection.py), `agent_reflection`       | Alternative memory: an extra model call summarizes accumulated experience and replaces history with a reflection. The paper evaluates this separately from cumulative memory.                                                                           |
| [opinion_dynamics_oss.py](../examples/llm-agent-opinion-dynamics-main/scripts/opinion_dynamics_oss.py), `get_llm_response`, `initialize_model` | Local-model variant using Transformers, explicit text histories, and CUDA generation rather than a local inference server.                                                                                                                              |
| [opinion_dynamics_control_v4.py](../examples/llm-agent-opinion-dynamics-main/scripts/opinion_dynamics_control_v4.py), `main`                   | A no-interaction control: selected agents report opinions without receiving another agent's message.                                                                                                                                                    |
| [OTS_opinion_extractor.py](../examples/llm-agent-opinion-dynamics-main/scripts/OTS_opinion_extractor.py), paper Appendices I and N             | Separate FLAN-T5-XXL classification and human validation. This measurement pipeline is deliberately not part of the new implementation.                                                                                                                 |
| `bias_diversity_calculator*.py`, `every_topic_metrics.py`, plotting scripts                                                                    | Downstream calculations and presentation; outside issue #5.                                                                                                                                                                                             |

### Reconstructed execution semantics

The paper's baseline uses 10 agents, 100 pairwise steps, a five-level opinion scale, and cumulative memory. It samples ordered speaker/listener roles from a fully mixed population; it does not implement an explicit ER, WS, or block-structured graph. A step is **one directed exchange**, not a simultaneous update of every agent. In the representative script, `agent_j` speaks and `agent_i` listens; names differ from the paper's notation, so role names should replace positional labels in the new code.

Only the listener's stored numerical opinion changes during a step. The speaker remembers writing its message; the listener remembers the received message and its own response. Unselected agents retain their state. The reference removes automatically added request/response messages and inserts curated historical descriptions instead. Thus memory is an explicit modeling choice, not simply the entire API conversation log.

The paper describes external classification, while the scripts support both self-ratings and no-rating prompts. These paths must not be conflated. In `opinion_dynamics_v2.py`, `extract_belief` returns zero for the no-rating path and otherwise takes the last matching signed digit. Neither is a suitable structured opinion contract. Zero can represent a real neutral opinion and must never stand in for missing data.

Other details to avoid copying are module-level arguments inside agents, process-global reflection bookkeeping, retry paths that enter a debugger, and partially controlled randomness. In the inspected `v2` script, the CLI seed is used for persona sampling but does not seed the imported pair-selection/shuffle functions. In the OSS generation helper, temperature and output limits are hard-coded. The replacement must record and apply effective configuration explicitly.

## Architectural choice

Three approaches were considered:

1. **A small simulation package around a LangChain agent and llama.cpp server — selected.** The runner owns time, graph traversal, state commits, and persistence. LangChain owns bounded model invocation and typed responses. This preserves inspectable experimental semantics.
2. Port the reference scripts and replace their model client. This is initially shorter but retains duplicated experiment logic, implicit state, and fragile output handling.
3. Give an autonomous multi-agent framework responsibility for choosing interactions and memory. This obscures the saved schedule and adds unrequested behavior to the model.

Agents here are independent simulated identities sharing one inference backend. They do not choose their next conversational partner or execute external tools. A LangChain agent is the execution mechanism for each scheduled action; the simulation runner remains the authority over state and ordering.

### Proposed modules and contracts

| Module under `src/complex_systems/llm/` | Responsibility                                                            | Main contract                                                         |
| --------------------------------------- | ------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| `schemas.py`                            | Strict typed configuration, opinions, replies, events, and snapshots      | Versioned Pydantic models; no network access                          |
| `scenario.py`                           | Load and validate topic, personas, assignments, graph, limits             | `load_scenario(path) -> Scenario`                                     |
| `schedule.py`                           | Resolve or load ordered interactions before inference                     | `build_schedule(scenario) -> list[Interaction]`                       |
| `prompts.py`                            | Render identity, topic, memory, and action instructions                   | Pure rendering from explicit inputs                                   |
| `memory.py`                             | Build agent-local cumulative experiences                                  | Pure append/render operations                                         |
| `backend.py`                            | Local llama.cpp connection, structured-output adaptation, request tracing | Configured LangChain chat model plus bounded invocation               |
| `agent.py`                              | Execute write/review actions against a state snapshot                     | `write(state) -> WriteReply`; `review(state, message) -> ReviewReply` |
| `simulation.py`                         | Execute schedule and atomically accept valid exchanges                    | `run(scenario, schedule, backend, store) -> RunResult`                |
| `storage.py`                            | Persist attempts, committed events, snapshots, and exports                | Append records; derive trajectories from committed events             |
| `cli.py`                                | Validate a scenario, run it, export trajectory/review records             | Thin entry point with no modeling logic                               |

Keep scenarios in `scenarios/`, versioned prompt templates in `prompts/llm/`, and generated artifacts in `runs/<run_id>/`. Tests use a fake backend for most cases. Exact packaging and command names are implementation choices; the boundaries above are the design contract. No dependency on the copied research scripts is required at runtime.

## Typed opinion and response contract

The proposed first schema uses a discrete direction and strength, preserving the paper's five semantic categories without deriving a score from language:

```text
Opinion
  position: "oppose" | "neutral" | "support"
  strength: 0 | 1 | 2

WriteReply
  text: non-empty string
  opinion: Opinion

ReviewReply
  text: non-empty string
  opinion: Opinion
```

`strength` means intensity of agreement/disagreement with the exact topic proposition: 0 for neutral, 1 for slight, 2 for strong. It is not confidence, factual accuracy, persuasiveness, or probability. Neutral requires strength 0; support and opposition require strength 1 or 2. These are proposed schema semantics, not an aggregate measure. Initial opinions use the same type. Mapping the pair to a signed scalar or another model's numerical domain is deferred.

The model returns both fields explicitly alongside its verbal statement. Use strict types, forbid additional fields, and reject invalid combinations; do not coerce strings, floats, or booleans into integers. A missing opinion is an invalid response, not neutrality. Schema validation establishes structure and allowed values, not semantic agreement with the text.

The runner supplies identifiers, topic ID, action type, timestamps, and message references. Do not let generated IDs establish provenance. The listener receives only the speaker's `text`, matching the reference's natural-language exposure; the speaker's private structured opinion is not an extra social signal.

A write action is expression, not a new belief-update phase. Its opinion must equal the speaker's current stored opinion; disagreement is logged as a write-state consistency failure and handled by the bounded retry policy. This is an intentional constraint of the adaptation, preserving the listener-only update rule. A valid review may retain or change both opinion fields. The accepted review becomes the listener's current opinion directly, with no classifier or arithmetic update rule.

## Scenario and schedule

Each resolved scenario stores:

- One stable topic ID and the exact proposition, language, and framing. Positive/negative stance is always relative to that proposition, not to presumed truth.
- Stable agent IDs, persona text, and explicit initial `Opinion` assignments. Keep demographic persona attributes separate from initial stance.
- A serialized graph with stable node IDs, edge direction semantics, and generation metadata if generated elsewhere.
- An explicit ordered schedule, population size, step count, and separately named schedule and generation seeds.
- Prompt/schema versions, cumulative-memory policy, closed-world mode, inference options, and failure limits.

For the first smoke scenario, use five agents, one at each allowed opinion category, a complete graph, and ten exchanges. A larger 10-agent/100-step scenario can approximate the paper's experimental scale after the small run works. Neither size is hard-coded into the engine.

An interaction contains `step`, `round`, `speaker_id`, and `listener_id`. Steps increase monotonically and execute sequentially. A round is a declared grouping of exchanges; it does not imply that all agents participate. State becomes visible immediately after each accepted exchange, including to later exchanges in the same round. The selected interpretation of the task's “reads neighbors in a round” is scheduled pairwise exposure, not reading all neighbors at once.

For a generated schedule, sample uniformly from the sorted list of valid directed edges, with replacement, using a dedicated seeded RNG. An undirected edge yields both directions. On a complete graph this matches uniformly sampled distinct ordered pairs. On an irregular graph it weights participation by degree; document that choice rather than silently switching to uniform-node sampling. Alternatively, consume a provided schedule unchanged so the classical-model work can use identical interactions.

Validate every scheduled edge, reject self-interactions and unknown agents, and save the resolved graph and schedule before calling the model. Isolated nodes remain at their initial states and are marked unexposed; a requested nonempty generated schedule on an edgeless graph is invalid. ER/WS/block-graph research and synchronous all-neighbor updates are not required for this issue; graph import is the integration boundary.

## One exchange and its state transition

1. Read the scheduled pair and take pre-step snapshots of both agents.
2. Render a write request using the speaker's persona, initial-state history, current typed opinion, and cumulative experiences. Obtain and validate `WriteReply`.
3. Render the listener's review request using its own state plus the accepted speaker text. Obtain and validate `ReviewReply`. Do not reveal any other agent's memory or the speaker's private opinion fields.
4. Stage a write experience for the speaker and a review experience for the listener. The latter includes the received text and the listener's own text and typed opinion.
5. Persist a committed event containing both replies and state changes. Only then publish the new in-memory state: append both experiences, increment action counts, set previous-action markers, and replace the listener's opinion.
6. Export the post-step population snapshot. The speaker and unselected agents retain their previous opinions; this is state persistence with provenance, not a new model observation.

The initial snapshot is step 0 and is labeled `source=initial_assignment`. Subsequent trajectory rows identify whether the agent was updated or unchanged and reference its last actual opinion observation. A successful run has `(steps + 1) × agents` snapshot rows and one committed exchange per scheduled step.

## Persona and memory

Use cumulative memory for issue #5. Preserve immutable identity/persona and an explicitly historical initial opinion. Avoid rewriting all persona prose into past tense. Render the current accepted opinion separately so the initialization is not repeatedly presented as a command to reset beliefs.

Store structured experiences and render chronological descriptions equivalent to the reference's six previous/current-action transitions. A write experience records the agent's own statement; a review experience records the received statement and its own response. Never append unsuccessful attempts, validation messages, or backend traces to social memory.

The application owns memory. Each invocation receives a freshly assembled request from the corresponding agent snapshot; LangChain scratch messages must not become an implicit second history. If persistence/checkpointing is used, isolate it by run and agent, and keep it subordinate to the committed event store.

Use closed-world instructions for the baseline and no external tools. These instructions constrain the experiment but cannot remove pretrained knowledge. Keep confirmation bias absent in the first scenario. Reflection, sliding windows, retrieval memory, and bias/no-interaction experiments are later variants, not automatic fallbacks.

Check rendered prompt size against the pinned model's tokenizer/chat template, reserving output capacity. Fail with `context_limit` before a call that cannot fit. Disable or detect server-side context shifting/truncation in the pinned setup; never silently discard experiences or switch to summarization. Save actual prompt text and token-accounting metadata so this policy can be audited.

## llama.cpp and LangChain integration

Run a pinned `llama-server` build locally with a pinned GGUF instruct model, initially in the 7–8B range if hardware permits. A shared server keeps model weights separate from per-agent state. The server documents an OpenAI-compatible chat endpoint and schema-constrained JSON generation; compatibility must be verified for the selected build and chat template. [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

Use a LangChain agent with no external tools, a chat-model adapter pointed at the local server, and explicit provider-native structured output. LangChain exposes `ProviderStrategy` and validated `structured_response` results; avoid automatic strategy selection for a custom local model name. [LangChain structured-output documentation](https://docs.langchain.com/oss/python/langchain/structured-output).

The backend adapter must translate the emitted schema/request format to the exact server build and retain the raw response. Before simulation, a capability probe must establish that the selected model, chat template, adapter, and server actually support both reply schemas and reject malformed values. Pin the working dependency versions. Do not assume an OpenAI-compatible endpoint supports every client option. If the native-schema path does not work, fail preflight and repair the integration; do not silently switch to prose extraction or an autonomous tool loop.

Treat transport response handling and Pydantic validation as separate checks. Server-side constraints do not replace cross-field validators or the write-state consistency check. Disable hidden client retries and bound agent execution so the runner can account for every attempt.

## Failure policy, reproducibility, and cost

Allow at most three attempts per action, with explicit connection and response timeouts. Retry transient transport failures with bounded backoff. For malformed structured output, retry from the same pre-action state with a format-only correction explaining the schema error; preserve every request and response. For a write-state mismatch, remind the agent to express its current supplied opinion. Retry seeds are deterministic functions of run seed, step, role, and attempt, and are recorded.

On exhaustion, persist a failed step and stop the run as incomplete. No partial exchange is committed: even if a speaker reply succeeded, a failed listener review must not update either agent's memory. Successful raw calls remain available as attempted artifacts. A crash after durable commit but before export can be recovered by rebuilding exports from committed events; automatic continuation of interrupted model execution is not required in issue #5.

Record at least:

- Model family/name, source revision, GGUF filename and content hash, parameter size, and quantization.
- llama.cpp commit/build/version, complete launch configuration, chat-template content/hash, hardware/backend, context capacity, and concurrency settings.
- Python and dependency versions, repository revision, schema/prompt versions and hashes, and resolved scenario/graph/schedule hashes.
- Effective temperature, seed, sampling parameters, stop conditions, token caps, and timeouts per request, including inherited server defaults.
- All attempts, errors, validation results, finish reasons, token usage where available, wall-clock duration, and server timings where available.

Use one inference request at a time initially. Give schedule generation its own RNG, independent of generation/retry seeds. Start the smoke run at an explicitly configured temperature such as 0.0; it is a debugging setting, not a claim of scientific equivalence to the paper's 0.7 setting. Fixed seeds and configuration improve repeatability but do not guarantee identical generation across hardware or backend versions.

Operational cost means elapsed time, request counts including retries, token counts, and measured resource usage if available. Unknown usage remains null, not zero. Do not invent electricity or financial cost from unavailable telemetry. Record operational totals only; population measures remain out of scope.

## Artifacts and the analysis boundary

| Artifact in `runs/<run_id>/`                   | Contents                                                                                                                 |
| ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `manifest.json`                                | Schema version, run status, resolved configuration, model/runtime provenance, timestamps, and completion/failure details |
| `scenario.json`, `graph.json`, `schedule.json` | Exact resolved inputs, including personas and initial opinion assignments                                                |
| `attempts.jsonl`                               | Per-call inputs, raw outputs, request parameters, errors, retries, validation, timing, and token usage                   |
| `events.jsonl`                                 | Accepted exchanges only: role IDs, texts, typed opinions, memory changes, and pre/post-state references                  |
| `trajectory.jsonl` / `trajectory.csv`          | Step/agent snapshots with position and strength as separate columns, source type, update flag, and observation reference |
| `review_sample.jsonl`                          | Seeded sample of accepted statements, linked structured fields, and space for human consistency annotations              |
| `review_notes.md`                              | Human observations of persona adherence and text/opinion/strength consistency, with event references                     |

Use stable IDs and schema versions rather than filenames encoding the experiment. Store human annotations separately from original model responses; manual corrections must not rewrite the simulated trajectory.

The later issue consumes raw statements, typed opinions, and provenance. It owns scalar encodings, aggregate metrics, analysis of outcomes, classical-model comparisons, and any future reassessment of measurement methodology. The simulation must remain runnable without that analysis code.

## Verification and acceptance for implementation

Use a fake structured-response backend to verify behavior independently of model quality:

- Schedule replay is identical for the same resolved inputs; every exchange follows a valid edge, and retries cannot consume schedule randomness.
- A three-agent scripted example proves listener-only opinion changes, sequential visibility, isolated memory, and unchanged-state provenance.
- Invalid enum values, strength types, contradictory position/strength pairs, empty text, extra fields, and missing opinions fail validation without imputation.
- A valid writer followed by an exhausted listener failure leaves both pre-step states intact and produces a clearly incomplete run.
- A context-limit failure cannot silently truncate memory; failed attempts cannot contaminate later prompts.
- Rebuilding trajectories from committed events reproduces snapshots exactly, including step 0.

Then run the local capability probe and the five-agent/ten-step smoke scenario with recorded seeds and temperature. Inspect a fixed seeded sample spanning initial positions and both write/review actions for agreement between text and typed fields. Record mismatches as evidence; do not automatically repair them or introduce a text classifier. This replaces the original issue's self-report-versus-external-classifier comparison under the clarified scope.

Implementation is complete when the small run yields all scheduled exchanges and full trajectories, provenance and costs are present, failures are represented honestly, and the README documents installation, model acquisition/hash verification, server startup, scenario execution, artifact inspection, and the smoke-run procedure on a second computer. The README must distinguish commands that exist from examples and report the actual tested model/hardware. Running the design document itself does not satisfy those implementation criteria.

## Intentional differences from the reference

- llama.cpp plus a current LangChain agent replaces hosted ChatOpenAI/legacy chains and direct Transformers inference.
- Direct typed self-report replaces FLAN-T5 classification. This changes the observation method and may affect behavior; the paper's classifier validation does not validate this new method.
- Explicit graphs and saved schedules generalize the paper's fully mixed pair selection while keeping its sequential dyadic exchange semantics.
- Structured state and transactional memory updates replace mutable conversation buffers and brittle parsing.
- Cumulative memory and one baseline scenario are sufficient for issue #5. Reflective memory, all experimental conditions, and final calculations are deliberately deferred.
