## 1. Najważniejsze decyzje projektowe

Rekomenduję jeden wspólny silnik eksperymentalny, ale oddzielne implementacje dynamiki modeli. Nie należy zmieniać oryginalnych modeli tylko po to, żeby wykonywały identyczne operacje.

Wspólne powinny być:

1. Scenariusz: agenci, opinie początkowe, sieć, temat, persony i harmonogram interakcji.
2. Reprezentacja obserwowanych opinii oraz zasady ich przekształcania do wspólnej skali.
3. Definicja czasu eksperymentalnego i punktów pomiarowych.
4. Format zapisu trajektorii, interakcji, wypowiedzi i metadanych.
5. Implementacja metryk, klasyfikacji stanów i procedur statystycznych.
6. Ziarna losowości, identyfikatory scenariuszy i przebiegów.
7. Procedura odtwarzania eksperymentów.

Różnić mogą się wyłącznie mechanizmy aktualizacji opinii oraz związane z nimi parametry.

### Trzy poziomy porównywalności

| Poziom        | Co musi być identyczne?                            | Co można porównywać?                         |
| ------------- | -------------------------------------------------- | -------------------------------------------- |
| 1. Scenariusz | Sieć, agenci, opinie początkowe, temat, ekspozycje | Wpływ mechanizmu aktualizacji                |
| 2. Obserwacja | Skala opinii, punkty pomiarowe, metryki            | Trajektorie i stany końcowe                  |
| 3. Statystyka | Powtórzenia, warunki eksperymentalne, agregacja    | Różnice między modelami i niepewność wyników |

To rozróżnienie jest istotne, ponieważ identyczne dane wejściowe nie oznaczają identycznej dynamiki ani identycznej ilości informacji przetwarzanej przez modele.

W szczególności:

- Deffuant aktualizuje opinie podczas spotkań parami.
- HK agreguje jednocześnie opinie wielu sąsiadów.
- Baumann wykorzystuje ciągłą dynamikę opinii i zmieniające się interakcje.
- LLM przetwarza wypowiedzi językowe, historię i instrukcje persony.

Dlatego należy oddzielić porównanie w kontrolowanych warunkach od reprodukcji oryginalnego modelu z publikacji.

## 2. Co dokładnie wynika z podanych publikacji?

### 2.1. Deffuant i in. (2000) — losowe interakcje parami

Model Deffuanta jest najbliższym matematycznym odpowiednikiem eksperymentu z agentami LLM komunikującymi się parami.

Każdy agent posiada opinię ciągłą \\(x_i(t)\\). Dwa agenty mogą zmienić poglądy, jeżeli odległość między nimi jest mniejsza niż próg ufności \\(\varepsilon\\).

Dla pary \\(i,j\\):

\\[ |x_i-x_j|<\varepsilon \\]

aktualizacja ma postać:

\\[ x_i(t+1)=x_i(t)+\mu(x_j(t)-x_i(t)) \\]

\\[ x_j(t+1)=x_j(t)+\mu(x_i(t)-x_j(t)) \\]

gdzie \\(\mu\in[0,0.5]\\) określa szybkość kompromisu.

Ważne właściwości:

- Duże \\(\varepsilon\\) sprzyja konsensusowi.
- Małe \\(\varepsilon\\) sprzyja powstawaniu oddzielnych klastrów.
- \\(\mu\\) wpływa przede wszystkim na szybkość zbieżności.
- Symetryczna aktualizacja zachowuje średnią opinię populacji.
- Ograniczenie kontaktów do krawędzi sieci może prowadzić do fragmentacji, której nie byłoby w populacji w pełni wymieszanej.

Model pozwala sprawdzić, czy zmiany opinii LLM można wyjaśnić mechanizmem kompromisu z ograniczonym zaufaniem.

Konsekwencja implementacyjna: zapisywać dla każdej interakcji opinie obu agentów przed aktualizacją, odległość opinii, informację o spełnieniu warunku ufności i opinie po aktualizacji.

Oryginalne równania i własności modelu potwierdza przegląd Castellano i in.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.stat.berkeley.edu&sz=32)

stat.berkeley.edu+2

### 2.2. Hegselmann–Krause (2002) — aktualizacja synchroniczna

Model HK uwzględnia jednocześnie wszystkie opinie znajdujące się w obszarze ufności danego agenta.

W wersji ograniczonej do sieci:

\\[ \mathcal N_i^\varepsilon(t)= \\{i\\}\cup \\{j:(i,j)\in E,\ |x_i(t)-x_j(t)|\leq\varepsilon\\} \\]

\\[ x_i(t+1)= \frac{1}{|\mathcal N_i^\varepsilon(t)|} \sum\_{j\in\mathcal N_i^\varepsilon(t)}x_j(t) \\]

Wszyscy agenci wykonują aktualizację na podstawie tego samego stanu sieci i opinii z chwili \\(t\\).

Nie wolno więc aktualizować agentów po kolei i od razu wykorzystywać ich nowych opinii. Zmieniłoby to model.

W oryginalnej pracy analizowane są również asymetryczne przedziały ufności. Autorzy wykazują, że mogą one powodować przesuwanie średniej opinii i wzmacniać polaryzację.

Konsekwencja implementacyjna: HK musi mieć jawnie określony tryb aktualizacji `synchronous`, a stan sprzed aktualizacji powinien zostać zachowany jako niemodyfikowana migawka.

Na sieciach ER, WS i SBM implementujemy wersję HK ograniczoną topologicznie. Jest to rozszerzenie względem klasycznego wariantu, w którym potencjalnym partnerem jest cała populacja.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.jasss.org&sz=32)

jasss.org+2

### 2.3. Baumann i in. (2020) — polaryzacja i komory echa

To model jakościowo odmienny od Deffuanta i HK.

Autorzy opisują dynamikę:

\\[ \frac{dx_i}{dt} = -x_i+ K\sum_j A\_{ij}(t)\tanh(\alpha x_j) \\]

gdzie:

- \\(K\\) — siła wpływu społecznego;
- \\(\alpha\\) — kontrowersyjność tematu, kontrolująca nieliniowość wpływu;
- \\(A\_{ij}(t)\\) — skierowana, zmienna w czasie sieć interakcji.

Dodatkowo prawdopodobieństwo kontaktu jest zależne od podobieństwa opinii:

\\[ p\_{ij}(t)\propto |x_i(t)-x_j(t)|^{-\beta} \\]

Parametr \\(\beta\\) kontroluje homofilię, czyli preferencję kontaktu z osobami o podobnych poglądach.

W modelu występują też aktywność agentów i prawdopodobieństwo wzajemności kontaktu.

Istotne obserwacje autorów:

- Słaby wpływ i niewielka kontrowersyjność sprzyjają neutralnemu konsensusowi.
- Silny wpływ może prowadzić do radykalizacji.
- Homofilia może prowadzić do dwóch przeciwnych obozów.
- Stan spolaryzowany może być metastabilny — w dłuższym okresie może przekształcić się w dominację jednego obozu.

Kluczowa uwaga: oryginalny model Baumanna nie opiera się na jednej statycznej sieci ER, WS ani SBM, ale na dynamicznej sieci typu activity-driven.

Dlatego należy przygotować dwa warianty:

- `baumann_original` — model z oryginalną dynamiką kontaktów, służący do reprodukcji wyników publikacji.
- `baumann_static` — wariant eksperymentalny, w którym oddziaływania ogranicza wspólna sieć scenariusza.

Nie należy przedstawiać wyników drugiego wariantu jako bezpośredniej reprodukcji publikacji.

Co więcej, oryginalne opinie Baumanna nie są ograniczone do przedziału \\([-1,1]\\). Należy przechowywać ich wartości surowe, a skalę wspólną traktować jako osobną reprezentację obserwacyjną.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://journals.aps.org&sz=32)

APS Journals+1

### 2.4. Chuang i in. (2024) — agenci LLM

To najważniejsza praca dla projektu porównawczego.

Autorzy zastosowali:

| Element               | Konfiguracja publikacji                             |
| --------------------- | --------------------------------------------------- |
| Liczba agentów        | 10, w analizie wrażliwości również 20               |
| Liczba kroków         | 100, dla większej populacji 200                     |
| Mechanizm kontaktów   | Losowy nadawca i odbiorca                           |
| Skala opinii          | \\(\\{-2,-1,0,1,2\\}\\)                             |
| Model podstawowy      | GPT-3.5-Turbo-16k                                   |
| Temperatura           | 0,7                                                 |
| Pomiar opinii         | Klasyfikator FLAN-T5-XXL                            |
| Pamięć                | Kumulatywna lub refleksyjna                         |
| Nastawienie poznawcze | Brak, słaby lub silny confirmation bias             |
| Metryki               | Bias (średnia) i Diversity (odchylenie standardowe) |

W pojedynczym kroku jeden agent generuje wypowiedź, drugi ją odbiera i reaguje, a następnie jego wyrażona opinia jest klasyfikowana.

Wyniki publikacji wskazują na dryf ku poglądom zgodnym z wiedzą naukową oraz większą fragmentację po wprowadzeniu uprzedzeń poznawczych w promptach.

Autorzy zastosowali także warunki kontrolne bez interakcji, aby sprawdzić, na ile zmiany poglądów wynikają z samego modelu językowego, a nie ze społecznego wpływu innych agentów.

Konsekwencje dla projektu:

1. Konieczny jest eksperyment kontrolny bez kontaktów.
2. Należy oddzielnie mierzyć efekt persony, pamięci i promptu.
3. Wypowiedź tekstowa i numeryczna ocena poglądu muszą być rejestrowane oddzielnie.
4. Nie wystarczy porównać wyłącznie końcowej średniej.
5. Należy mierzyć rozbieżność między początkową opinią przypisaną agentowi a opinią rzeczywiście przez niego wyrażaną.

Wyniki Chuang i in. stanowią hipotezy dla wybranego LLM, a nie oczekiwany rezultat.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://aclanthology.org&sz=32)

ACL Anthology+3

### 2.5. Pozostałe publikacje

| Publikacja                           | Znaczenie dla architektury projektu                                                                                                                                                  |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Castellano, Fortunato, Loreto (2009) | Uzasadnia analizę stanów zbiorowych, przejść fazowych, wpływu topologii i zmienności między przebiegami.                                                                             |
| Park i in. (2023)                    | Dostarcza wzorca architektury agenta z pamięcią, refleksją i planowaniem. Nie wymaga jednak implementowania pełnej architektury generatywnych agentów w podstawowej wersji projektu. |
| Gao i in. (2024)                     | Systematyzuje problemy modelowania agentowego z LLM, w tym definiowanie środowiska, zachowań agentów, ewaluację i ograniczenia wiarygodności symulacji.                              |

Wniosek z tych prac: do eksperymentu podstawowego wystarczy agent z personą, pamięcią interakcji i kontrolowanym mechanizmem zmiany opinii. Refleksję i złożone planowanie należy traktować jako kolejne warianty eksperymentalne.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://journals.aps.org&sz=32)

APS Journals+2

## 3. Wspólna specyfikacja scenariusza eksperymentalnego

Scenariusz powinien być niezależny od modelu, czyli nie powinien zawierać parametrów Deffuanta, HK ani konkretnego LLM.

Proponuję następujące pojęcia:

- `scenario` — niezmienne środowisko: sieć, agenci, temat, opinie początkowe, zaplanowane interakcje.
- `model_config` — algorytm aktualizacji opinii i jego parametry.
- `run` — wykonanie konkretnego modelu na konkretnym scenariuszu.
- `event` — pojedyncze zdarzenie kontaktu albo aktualizacji.
- `snapshot` — stan opinii wszystkich agentów w określonym punkcie pomiarowym.
- `metrics` — wartości obliczone ze snapshotów wspólnym kodem.

Relacja:

```
Scenario A
│
├── Deffuant, epsilon=0.5, mu=0.3
├── Deffuant, epsilon=1.0, mu=0.3
├── HK, epsilon=0.5
├── Baumann, K=..., alpha=...
├── LLM, temperature=0.0
├── LLM, temperature=0.7
└── LLM, persona=confirmation_bias
         │
         ▼
  Wspólny format wyników
         │
         ▼
  Wspólny silnik metryk
         │
         ▼
  Porównania i wykresy
```

### 3.1. Skala opinii

Proponuję rozdzielić trzy reprezentacje.

| Reprezentacja  | Zakres                    | Zastosowanie                            |
| -------------- | ------------------------- | --------------------------------------- |
| `opinion_raw`  | Rzeczywista domena modelu | Obliczanie dynamiki klasycznej          |
| `opinion_bin`  | `-2, -1, 0, 1, 2`         | Wspólna, dyskretna ocena opinii         |
| `opinion_norm` | `-1, -0.5, 0, 0.5, 1`     | Porównywanie modeli i obliczanie metryk |

Znaczenie pięciu kategorii:

| `opinion_bin` | `opinion_norm` | Interpretacja                     |
| ------------- | -------------- | --------------------------------- |
| -2            | -1,0           | Zdecydowanie przeciw              |
| -1            | -0,5           | Raczej przeciw                    |
| 0             | 0              | Neutralnie / stanowisko pośrednie |
| +1            | +0,5           | Raczej za                         |
| +2            | +1,0           | Zdecydowanie za                   |

Przyjmujemy, że dodatnie wartości oznaczają poparcie dla jednego, ustalonego twierdzenia.

Nie mogą oznaczać raz poparcia dla teorii spiskowej, a raz poparcia dla naukowego konsensusu, ponieważ odwróciłoby to interpretację metryk.

Dla klasycznych modeli na przedziale \\([-1,1]\\) przyjmujemy:

\\[ q(x)= \begin{cases} -2 & x<-0.75\\\ -1 & -0.75\le x<-0.25\\\ 0 & -0.25\le x<0.25\\\ 1 & 0.25\le x<0.75\\\ 2 & x\ge0.75 \end{cases} \\]

\\[ x\_{\mathrm{norm}}=\frac{q(x)}{2} \\]

Dla modelu Baumanna projekcja używa wartości `opinion_raw`, ale nie zmienia oryginalnego stanu. Wszystko poniżej -0,75 otrzymuje kategorię -2, a wszystko powyżej 0,75 kategorię +2.

Zasada: metryki porównawcze obliczamy na `opinion_norm`, natomiast dynamikę modelu klasycznego zawsze na `opinion_raw`.

Dzięki temu dyskretyzacja nie wpływa na zachowanie Deffuanta i HK.

Trzeba jednak zapisać wersję progów dyskretyzacji. Inny sposób mapowania opinii może istotnie zmienić wyniki.

### 3.2. Tematy wypowiedzi

Rekomenduję dwa tematy w eksperymencie podstawowym:

| ID    | Twierdzenie                                                                                        | Uzasadnienie                                                      |
| ----- | -------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| `T01` | „Działalność człowieka istotnie przyczynia się do współczesnego globalnego ocieplenia”.            | Temat naukowy, pozwala badać możliwy dryf LLM ku wiedzy naukowej. |
| `T02` | „Praca zdalna powinna być domyślną formą pracy tam, gdzie obowiązki pozwalają na jej wykonywanie”. | Temat normatywny, bez jednoznacznej odpowiedzi prawda/fałsz.      |

T01 jest bliższy badaniu Chuang i in., natomiast T02 pozwala sprawdzić, czy wyniki nie są wyłącznie konsekwencją skłonności LLM do podawania odpowiedzi zgodnych z wiedzą faktograficzną.

Każdy temat powinien zawierać:

```
{
  "topic_id": "T02",
  "statement": "Praca zdalna powinna być domyślną formą pracy tam, gdzie obowiązki pozwalają na jej wykonywanie.",
  "language": "pl",
  "topic_type": "normative",
  "positive_pole": "poparcie dla twierdzenia",
  "negative_pole": "sprzeciw wobec twierdzenia",
  "ground_truth": null,
  "framing_id": "neutral_v1"
}
```

Dla tematów faktograficznych dopuszczamy dodatkowo `ground_truth: true`, ale nie uwzględniamy prawdziwości stanowiska w definicji konsensusu lub polaryzacji.

Warianty framingu, czyli sposobu sformułowania twierdzenia, powinny mieć własne identyfikatory. Zmiana sformułowania nie może być ukrytą zmianą eksperymentu.

### 3.3. Rozkłady początkowe

Proponuję cztery podstawowe warianty.

Dla \\(N=20\\):

| ID          | Rozkład kategorii -2, -1, 0, +1, +2 | Hipoteza badawcza                                     |
| ----------- | ----------------------------------- | ----------------------------------------------------- |
| `balanced`  | 4, 4, 4, 4, 4                       | Czy populacja zróżnicowana osiąga konsensus?          |
| `polarized` | 10, 0, 0, 0, 10                     | Czy początkowe dwa obozy utrzymują się?               |
| `skewed`    | 16, 0, 0, 0, 4                      | Czy mniejszość zmienia opinię większości?             |
| `neutral`   | 0, 0, 20, 0, 0                      | Czy interakcje mogą wygenerować rozbieżność poglądów? |

Dla `skewed` trzeba wykonać również wersję z odwróconymi znakami, aby nie pomylić efektu większości z preferowaniem przez LLM określonej strony sporu.

Wartości przydzielamy agentom za pomocą osobnego generatora losowego.

W sieciach SBM nie należy automatycznie przypisywać pierwszemu blokowi opinii negatywnych, a drugiemu pozytywnych. Doprowadziłoby to do pomieszania efektów początkowego podziału i struktury sieci.

Takie skorelowanie powinno stanowić oddzielny wariant `block_aligned`.

### 3.4. Parametry populacji i czasu

Proponuję dwa profile wykonania.

| Parametr                  | `smoke` — testowanie kodu | `main` — eksperyment właściwy                      |
| ------------------------- | ------------------------- | -------------------------------------------------- |
| Agenci                    | 10                        | 20                                                 |
| Rundy porównawcze         | 10                        | 50                                                 |
| Próby interakcji na rundę | 10                        | 20                                                 |
| Łączna liczba kontaktów   | 100                       | 1000                                               |
| Snapshot                  | Po każdej rundzie         | Po każdej rundzie                                  |
| Stan początkowy           | Osobny snapshot `sweep=0` | Osobny snapshot `sweep=0`                          |
| Powtórzenia               | 1–3                       | 10 na warunek w analizie pilotażowej; docelowo 20+ |

50 rund i 1000 kontaktów są proponowanym punktem startowym, a nie uniwersalnym czasem zbieżności. Parametr ten należy zweryfikować na pilotażu, zwłaszcza dla wolno zbieżnych modeli klasycznych.

Przy \\(N=20\\) jeden agent będzie średnio odbiorcą 50 wiadomości, jeśli każdy agent ma równą szansę otrzymania kontaktu.

Koszt LLM zależy od liczby wywołań. Przy osobnym generowaniu wypowiedzi i odpowiedzi jeden scenariusz może wymagać około 2000 wywołań modelu, nie licząc klasyfikatora i ponowień.

Z tego powodu pełną siatkę parametrów trzeba budować dopiero po pomiarze kosztu pojedynczego scenariusza.

### 3.5. Sieci ER, WS i SBM

Dla głównej populacji 20 agentów proponuję zbliżony oczekiwany stopień węzła, około 6.

| Topologia              | Generator NetworkX          | Parametry                                      |
| ---------------------- | --------------------------- | ---------------------------------------------- |
| Erdős–Rényi            | `nx.erdos_renyi_graph`      | `n=20`, `p=6/19`                               |
| Watts–Strogatz         | `nx.watts_strogatz_graph`   | `n=20`, `k=6`, `p=0.1`                         |
| Stochastic Block Model | `nx.stochastic_block_model` | `sizes=[10,10]`, `p=[[0.55,0.10],[0.10,0.55]]` |

Przykładowy kod:

```
import networkx as nxdef generate_graph(kind: str, seed: int):    if kind == "ER":        graph = nx.erdos_renyi_graph(            n=20, p=6 / 19, seed=seed        )    elif kind == "WS":        graph = nx.watts_strogatz_graph(            n=20, k=6, p=0.1, seed=seed        )    elif kind == "SBM":        graph = nx.stochastic_block_model(            sizes=[10, 10],            p=[                [0.55, 0.10],                [0.10, 0.55]            ],            seed=seed,            directed=False        )    else:        raise ValueError(kind)    return graph
```

NetworkX potwierdza, że SBM wykorzystuje macierz prawdopodobieństw krawędzi między blokami, a WS losowo przepisuje część krawędzi pierścienia.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://networkx.org&sz=32)

NetworkX 3.7 documentation+1

Dla każdej wygenerowanej sieci należy zapisać rzeczywiste, a nie tylko zadane parametry:

| Metryka                      | Cel                                                  |
| ---------------------------- | ---------------------------------------------------- |
| `n_nodes`, `n_edges`         | Wielkość sieci                                       |
| `mean_degree`                | Gęstość kontaktów                                    |
| `density`                    | Udział istniejących krawędzi                         |
| `n_components`               | Liczba składowych spójności                          |
| `largest_component_fraction` | Możliwość globalnego rozprzestrzeniania opinii       |
| `average_clustering`         | Lokalna struktura kontaktów                          |
| `average_shortest_path`      | Odległości między agentami, tylko dla spójnych sieci |
| `modularity_by_block`        | Struktura społecznościowa dla SBM                    |

Sama zgodność oczekiwanego stopnia nie oznacza, że grafy są równoważne. Należy zapisywać ich rzeczywistą strukturę.

Jeżeli sieć jest niespójna, nie wolno automatycznie zmieniać jej krawędzi. Należy odnotować niespójność i zastosować z góry ustaloną politykę, np. pozostawienie izolowanych agentów bez interakcji.

### 3.6. Ziarna losowości

Co najmniej cztery niezależne ziarna:

```
{
  "seeds": {
    "network": 101,
    "initialization": 202,
    "interaction": 303,
    "llm": 404
  }
}
```

Dodatkowo polecam osobne ziarna dla przydziału person i losowania powtórzeń analitycznych.

Nie należy stosować jednego globalnego `np.random.seed()` dla całej aplikacji.

Zamiast tego:

```
rng_initial = np.random.default_rng(202)rng_interactions = np.random.default_rng(303)rng_personas = np.random.default_rng(505)
```

`seed_llm` może być przekazany do API tylko wtedy, gdy dany dostawca i model rzeczywiście obsługują taki parametr. Nie gwarantuje on automatycznie identycznej odpowiedzi.

Dlatego trzeba rozróżnić:

- replay — ponowne obliczenie wyników z zapisanych odpowiedzi;
- rerun — ponowne wywołanie LLM z tymi samymi ustawieniami.

Pierwsze powinno być deterministyczne. Drugie może nie być.

## 4. Najtrudniejszy problem: wspólna jednostka czasu

Nie można bezpośrednio uznać, że:

- jedna aktualizacja Deffuanta,
- jedna aktualizacja całej populacji HK,
- jeden krok numeryczny Baumanna,
- jedna rozmowa LLM

są równoważne.

Każda z tych operacji oznacza inną liczbę ekspozycji i aktualizacji.

### 4.1. Proponowana jednostka: `sweep`

Definiujemy:

- `event` — jedna zaplanowana próba przekazania informacji od nadawcy do odbiorcy;
- `sweep` — blok \\(N\\) zaplanowanych zdarzeń;
- `checkpoint` — punkt zapisania stanu po zakończeniu całego bloku.

Przy \\(N=20\\):

\\[ 1\ \text{sweep}=20\ \text{zaplanowanych ekspozycji} \\]

\\[ T=50\ \text{sweeps}=1000\ \text{ekspozycji} \\]

To jest jednostka budżetu ekspozycji, a nie uniwersalna jednostka czasu fizycznego.

Rzeczywista liczba ekspozycji na pojedynczego agenta może się różnić. Trzeba więc dodatkowo zapisywać `exposures_received` i `updates_applied`.

### 4.2. Harmonogram interakcji

Harmonogram generujemy raz, zapisujemy i przekazujemy wszystkim modelom.

Przykład:

| event_id | sweep | event_in_sweep | source | target |
| -------- | ----- | -------------- | ------ | ------ |
| 1        | 1     | 0              | 3      | 7      |
| 2        | 1     | 1              | 12     | 5      |
| 3        | 1     | 2              | 8      | 11     |
| …        | …     | …              | …      | …      |
| 20       | 1     | 19             | 4      | 9      |
| 21       | 2     | 0              | 7      | 3      |

`source` jest nadawcą, `target` odbiorcą.

Rekomenduję procedurę losowania:

1. Losujemy odbiorcę spośród węzłów mających przynajmniej jednego sąsiada.
2. Losujemy nadawcę spośród jego sąsiadów.
3. Zapisujemy skierowany kontakt `(source, target)`.
4. Nie zmieniamy harmonogramu na podstawie aktualnych opinii.

Dzięki temu każdy nieizolowany agent ma tę samą oczekiwaną liczbę kontaktów przychodzących.

Można także badać strategię losowania krawędzi, ale stanowi ona osobny parametr scenariusza.

Ważne: harmonogram nie powinien zależeć od aktualnego stanu modelu. Gdyby każdy model losował partnerów według własnych opinii, eksperymenty przestałyby korzystać z identycznych bodźców kontaktowych.

Dla modelu Baumanna z homofilią zależną od bieżącej opinii należy zastosować osobny protokół dynamicznych kontaktów i nie deklarować identyczności harmonogramów.

### 4.3. Dwa tryby wykonywania modeli

To rozróżnienie proponuję utrwalić w kodzie jako `protocol_mode`.

| Tryb               | Zastosowanie                                                                             |
| ------------------ | ---------------------------------------------------------------------------------------- |
| `matched_exposure` | Główny eksperyment porównawczy. Wszystkie modele otrzymują te same zaplanowane kontakty. |
| `native_dynamics`  | Weryfikacja zachowania oryginalnych modeli zgodnie z ich definicjami.                    |

#### Tryb `matched_exposure`

Deffuant: proponuję wariant skierowany, aktualizujący tylko odbiorcę:

\\[ x_j'=x_j+\mu(x_i-x_j) \\]

jeśli \\(|x_i-x_j|<\varepsilon\\).

Wariant ten należy nazwać `deffuant_directed`. Nie jest on oryginalnym, symetrycznym Deffuantem.

Jest jednak użyteczny, ponieważ odpowiada schematowi komunikacji, w którym jedna osoba mówi, a druga aktualizuje opinię.

LLM: nadawca generuje wiadomość, odbiorca otrzymuje wiadomość i aktualizuje swój stan. W podstawowej wersji historia odbiorcy się zmienia, a samo wygenerowanie wypowiedzi nie zmienia zapisanego stanu nadawcy.

HK: gromadzimy interakcje z całego `sweep`. Na początku zachowujemy \\(x(t)\\), po czym dla każdego odbiorcy obliczamy średnią z jego własnej opinii i różnych kompatybilnych nadawców, którzy pojawili się w harmonogramie danego bloku.

To wariant `hk_exposure`, czyli HK na czasowej sieci ekspozycji.

Jeśli ten sam nadawca wystąpi w bloku kilkakrotnie, należy jawnie określić, czy duplikaty są liczone jako osobne wpływy. Rekomenduję zbiór unikalnych nadawców, zgodny z interpretacją sąsiedztwa HK. Trzeba jednak odnotować, że LLM mógł widzieć wiadomość wielokrotnie.

Baumann: dla porównania używamy macierzy aktywnych kontaktów z danego bloku i wykonujemy ustaloną liczbę kroków całkowania. Krok numeryczny `dt` musi być zapisany osobno; nie należy utożsamiać go z pojedynczą wiadomością.

Wszystkie cztery modele zapisują snapshot na końcu tego samego `sweep`.

#### Tryb `native_dynamics`

Implementujemy osobno:

- oryginalnego dwustronnego Deffuanta;
- synchronicznego HK na pełnym sąsiedztwie dopuszczonym przez graf;
- oryginalną dynamikę Baumanna na sieci czasowej;
- podstawowy wariant komunikacji LLM.

Wyników `native_dynamics` nie należy zestawiać jako dosłownie identycznych interwencji. Można natomiast porównywać ich stany końcowe i dynamikę w znormalizowanym czasie, jasno zaznaczając różnice w ekspozycji.

### 4.4. Kryterium zatrzymania

Dla głównego eksperymentu rekomenduję:

Zatrzymywanie po ustalonej liczbie `sweeps`, nie po osiągnięciu konsensusu.

To zapewnia jednakowy horyzont obserwacji.

Jednocześnie dla każdej rundy należy obliczać, czy stan osiągnął stabilność.

Przykładowa diagnostyka:

\\[ v_t=\frac{1}{N}\sum_i |x_i(t)-x_i(t-1)| \\]

\\[ TV_t=\frac12\sum\_{k=-2}^{2} |p_k(t)-p_k(t-1)| \\]

gdzie \\(p_k(t)\\) to odsetek agentów w kategorii \\(k\\).

Proponowane kryterium stabilizacji:

- przez 5 kolejnych rund \\(v_t\le0.025\\);
- przez ten sam okres \\(TV_t\le0.05\\).

Progi są robocze i powinny zostać zatwierdzone przed eksperymentami właściwymi.

`stabilized=true` oznacza stabilność według przyjętej reguły, a nie matematyczny dowód osiągnięcia stanu stacjonarnego.

Jeżeli model osiągnie konsensus w rundzie 15, nadal wykonujemy go do rundy 50. Pozwala to wykryć, czy konsensus utrzymuje się, czy znika.

W modelu Baumanna jest to szczególnie istotne ze względu na metastabilność stanów spolaryzowanych.

# 5. Kontrakt danych w Pythonie

To najważniejsza część specyfikacji implementacyjnej.

Rekomenduję Pydantic v2 do walidacji danych, JSON do konfiguracji, JSONL do zdarzeń i CSV do trajektorii oraz metryk.

Wspólnym interfejsem nie powinny być obiekty wewnętrzne konkretnych modeli. Interfejsem powinny być zapisane, zwalidowane rekordy.

## 5.1. Struktura katalogów

```
opinion-dynamics/
├── configs/
│   ├── smoke.yaml
│   ├── base.yaml
│   └── experiments/
│       ├── deffuant.yaml
│       ├── hk.yaml
│       ├── baumann.yaml
│       └── llm.yaml
│
├── scenarios/
│   └── <scenario_id>/
│       ├── scenario.json
│       ├── agents.json
│       ├── edges.csv
│       ├── interactions.csv
│       └── checksums.json
│
├── prompts/
│   ├── system_v1.txt
│   ├── speaker_v1.txt
│   ├── listener_v1.txt
│   └── classifier_v1.txt
│
├── results/
│   └── <run_id>/
│       ├── manifest.json
│       ├── events.jsonl
│       ├── snapshots.csv
│       ├── messages.jsonl
│       ├── llm_calls.jsonl
│       ├── metrics.csv
│       └── summary.json
│
├── src/opinionlab/
│   ├── schemas.py
│   ├── scenarios.py
│   ├── network.py
│   ├── scheduler.py
│   ├── metrics.py
│   ├── classification.py
│   ├── runner.py
│   ├── models/
│   │   ├── base.py
│   │   ├── deffuant.py
│   │   ├── hk.py
│   │   ├── baumann.py
│   │   └── llm.py
│   └── analysis/
│       ├── statistics.py
│       ├── fitting.py
│       └── plots.py
│
├── tests/
├── pyproject.toml
├── README.md
└── uv.lock
```

Wyniki mają być traktowane jako niezmienne artefakty. Ponowne wykonanie nie może po cichu nadpisywać wcześniejszego przebiegu.

## 5.2. Typy i modele danych

Poniższy kod definiuje proponowany kontrakt podstawowych rekordów. Wszystkie implementacje powinny z niego korzystać.

```
    initial_bin: OpinionBinclass Scenario(StrictModel):    schema_version: str    scenario_id: str    topic: TopicSpec    n_agents: int = Field(gt=1)    n_sweeps: int = Field(gt=0)    exposures_per_sweep: int = Field(gt=0)    network_type: Literal["ER", "WS", "SBM"]    network_params: dict    initialization_type: str    interaction_policy: str    seeds: Seeds    agents: list[AgentSpec]    edges: list[EdgeSpec]    schedule: list[ExposureSpec]class ModelConfig(StrictModel):    model_family: ModelFamily    model_variant: str    protocol_mode: ProtocolMode    parameters: dict    implementation_version: strclass RunManifest(StrictModel):    schema_version: str    run_id: str    scenario_id: str    model: ModelConfig    repetition_id: int    execution_id: str    status: Literal[        "running", "completed",        "failed", "interrupted"    ]    started_at: str    finished_at: str | None = None    git_commit: str    python_version: str    package_versions: dict[str, str]    scenario_hash: str    prompt_hashes: dict[str, str]    provider: str | None = None    provider_model: str | None = None    model_revision: str | None = None    llm_seed_supported: bool | None = None
```

Wartości w `ModelConfig.parameters` powinny być dodatkowo walidowane przez modele specyficzne dla poszczególnych algorytmów, np. `DeffuantParameters`, `HKParameters`, `BaumannParameters` i `LLMParameters`.

Sama mapa `dict` nie gwarantuje poprawności parametrów.

Dodatkowe walidatory `Scenario` muszą sprawdzać:

- `len(agents) == n_agents`;
- unikalność identyfikatorów agentów i zdarzeń;
- `initial_norm == initial_bin / 2`;
- zakresy identyfikatorów wszystkich węzłów;
- brak pętli i zduplikowanych krawędzi w grafach nieskierowanych;
- zgodność wszystkich kontaktów z zapisanymi krawędziami;
- poprawną kolejność rund i zdarzeń;
- dokładnie `exposures_per_sweep` kontaktów na każdą rundę, jeśli tak określa polityka.

W przypadku niespójnych sieci nie należy generować fikcyjnych kontaktów dla izolowanych węzłów.

## 5.3. Kontrakt pojedynczego zdarzenia

Rekord zdarzenia powinien umożliwić odtworzenie:

1. Kto kontaktował się z kim.
2. Jaki był stan przed interakcją.
3. Czy wiadomość została dostarczona.
4. Czy nastąpiła aktualizacja.
5. Jaki był stan po aktualizacji.
6. Czy wystąpił błąd modelu lub klasyfikatora.

```
class InteractionResult(StrictModel):    run_id: str    scenario_id: str    event_id: int    sweep: int    source: int    target: int    source_pre_norm: float    target_pre_norm: float    target_post_norm: float    source_pre_raw: float | None = None    target_pre_raw: float | None = None    target_post_raw: float | None = None    exposure_delivered: bool    update_applied: bool    confidence_compatible: bool | None = None    opinion_changed: bool    message_id: str | None = None    response_id: str | None = None    status: Literal[        "ok", "skipped", "failed"    ]    error_code: str | None = None
```

Pole `update_applied` oznacza wykonanie reguły aktualizacji, niekoniecznie faktyczną zmianę opinii.

Przykład: jeżeli Deffuant przyjmuje dwie identyczne opinie, reguła może zostać zastosowana, ale `opinion_changed=false`.

W LLM sytuacja jest jeszcze istotniejsza: agent mógł otrzymać wiadomość, zmienić pamięć i nadal deklarować tę samą kategorię opinii.

Nie wolno utożsamiać braku zmiany kategorii z brakiem wpływu interakcji.

Dla aktualizacji synchronicznych powyższy rekord powinien wskazywać ekspozycję, natomiast aktualizację zagregowaną należy zapisać osobnym rekordem:

```
class BatchUpdate(StrictModel):    run_id: str    sweep: int    agent_id: int    input_event_ids: list[int]    pre_raw: float | None    post_raw: float | None    pre_norm: float    post_norm: float    compatible_sources: list[int]    update_rule: str
```

To rozdzielenie zapobiega sztucznemu przedstawianiu jednej synchronicznej aktualizacji HK jako wielu kolejnych aktualizacji parami.

## 5.4. Kontrakt snapshotu — najważniejsza tabela dla metryk

Każdy model musi zapisać jedną obserwację dla każdego agenta na każdym checkpointcie.

```
class OpinionSnapshot(StrictModel):    run_id: str    scenario_id: str    sweep: int = Field(ge=0)    agent_id: int = Field(ge=0)    opinion_bin: OpinionBin    opinion_norm: float = Field(ge=-1, le=1)    opinion_raw: float | None = None    observation_method: Literal[        "initial_assignment",        "classic_quantizer",        "llm_self_report",        "frozen_classifier"    ]    last_update_event_id: int | None = None    exposures_received_total: int = Field(ge=0)    updates_applied_total: int = Field(ge=0)    opinion_changes_total: int = Field(ge=0)
```

Przykładowy `snapshots.csv`:

| run_id | sweep | agent_id | opinion_raw | opinion_bin | opinion_norm | observation_method |
| ------ | ----- | -------- | ----------- | ----------- | ------------ | ------------------ |
| D001   | 0     | 0        | -1.0        | -2          | -1.0         | initial_assignment |
| D001   | 0     | 1        | 0.5         | 1           | 0.5          | initial_assignment |
| D001   | 1     | 0        | -0.72       | -1          | -0.5         | classic_quantizer  |
| D001   | 1     | 1        | 0.31        | 1           | 0.5          | classic_quantizer  |
| L001   | 0     | 0        | null        | -2          | -1.0         | initial_assignment |
| L001   | 0     | 1        | null        | 1           | 0.5          | initial_assignment |
| L001   | 1     | 0        | null        | -1          | -0.5         | frozen_classifier  |
| L001   | 1     | 1        | null        | 2           | 1.0          | frozen_classifier  |

Wiersze są wyłącznie ilustracją schematu, nie wynikiem symulacji.

### Wymagane niezmienniki

Dla każdego poprawnie zakończonego przebiegu:

\\[ \text{liczba snapshotów}=N(T+1) \\]

Dla \\(N=20\\), \\(T=50\\):

\\[ 20\cdot51=1020 \\]

Wymagane jest dokładnie 1020 wierszy.

Każdy `run_id`, `sweep`, `agent_id` musi być unikalnym kluczem tabeli.

Ponadto:

```
opinion_norm == opinion_bin / 2
```

oraz:

```
-1 <= opinion_norm <= 1
```

Jeśli agent nie otrzymał kontaktu, jego poprzedni obserwowany stan należy przenieść do następnego snapshotu. Nie oznacza to jednak wykonania nowego pomiaru.

Jeśli wystąpił błąd API albo brak poprawnej oceny, nie należy po cichu wpisywać opinii `0`. To tworzyłoby sztuczną neutralność.

Niekompletny przebieg powinien mieć `status="failed"` lub `interrupted`, a analiza powinna go wykluczyć albo zastosować jawnie opisaną politykę danych brakujących.

## 5.5. Osobny kontrakt LLM

W przypadku LLM trzeba rozdzielić:

- rzeczywistą wypowiedź;
- reakcję na wypowiedź;
- samodzielnie zadeklarowaną opinię;
- opinię przypisaną przez klasyfikator;
- pamięć agenta;
- metadane wywołań modelu.

Proponowany schemat:

```
class LLMMessage(StrictModel):    message_id: str    run_id: str    event_id: int    agent_id: int    message_type: Literal[        "utterance",        "reaction",        "memory_summary"    ]    text: str    stance_self_reported: OpinionBin | None = None    stance_classified: OpinionBin | None = None    classifier_id: str | None = None    classifier_version: str | None = Noneclass LLMCall(StrictModel):    call_id: str    run_id: str    event_id: int    agent_id: int    call_purpose: Literal[        "speaker",        "listener",        "classifier",        "memory_update"    ]    provider: str    model_id: str
```

`LLMCall` należy rozszerzyć o wersję parametrów generowania, takich jak `top_p`, `max_output_tokens`, `frequency_penalty`, jeśli dany model je obsługuje.

Ważny szczegół: rekordy wywołań muszą być zapisywane dla każdej próby, również nieudanej. Dobrze dodać `attempt_id` oraz jawnie wskazać próbę zaakceptowaną jako wynik zdarzenia.

Przechowywanie surowej odpowiedzi pozwala później zmienić klasyfikator i przeliczyć opinie bez ponownego uruchamiania kosztownej symulacji.

### Jak mierzyć opinię LLM?

Rekomenduję dwa pola:

- `stance_self_reported` — kategoria zadeklarowana przez agenta;
- `stance_classified` — kategoria ustalona przez zamrożony, niezależny klasyfikator na podstawie tekstu reakcji.

Do analizy porównawczej preferuję `stance_classified`. Należy jednak najpierw zwalidować klasyfikator i nie zmieniać go między warunkami eksperymentalnymi.

Jeśli nie ma zasobów na osobny klasyfikator, można zastosować ustrukturyzowane odpowiedzi LLM z polem `stance`, ale trzeba wtedy jawnie oznaczyć `observation_method="llm_self_report"`.

Nie należy mieszać wyników obu metod bez kontroli wpływu sposobu pomiaru.

Dobrą praktyką jest również ręczne ocenienie losowej próbki wypowiedzi przez dwóch niezależnych anotatorów, np. 100 reakcji, z zapisem rozbieżności i zgodności klasyfikatora.

### Zgodność opinii początkowej

Ważnym problemem jest to, że instrukcja „masz opinię +2” nie gwarantuje, że LLM faktycznie będzie ją wyrażać.

Dlatego należy przechowywać:

- `initial_bin` — przypisana opinia początkowa;
- `initial_expressed_bin` — opinia wyrażona w osobnym pomiarze kontrolnym;
- `initial_alignment` — czy obie kategorie są zgodne.

Podstawowa analiza może traktować przypisaną opinię jako stan początkowy eksperymentu, ale trzeba jasno opisać, że jest to stan zadany, niekoniecznie rzeczywista ukryta reprezentacja poglądu modelu.

Nie należy ukrywać niezgodności przez automatyczne modyfikowanie promptu lub zastępowanie odpowiedzi.

## 5.6. Identyfikatory i odtwarzalność

Proponuję następującą politykę:

| Pole                | Znaczenie                                                  |
| ------------------- | ---------------------------------------------------------- |
| `scenario_id`       | Deterministyczny skrót zawartości niezmiennego scenariusza |
| `run_id`            | Unikalny identyfikator wykonanego przebiegu                |
| `repetition_id`     | Numer powtórzenia danego warunku                           |
| `execution_id`      | Identyfikator konkretnego uruchomienia procesu             |
| `scenario_hash`     | SHA-256 kanonicznego zapisu scenariusza                    |
| `prompt_hash`       | SHA-256 dokładnej treści promptu                           |
| `model_config_hash` | SHA-256 konfiguracji modelu                                |
| `metric_version`    | Wersja definicji i implementacji metryk                    |

`scenario_id` powinien zależeć od zapisanych węzłów, krawędzi, opinii, tematu, person i interakcji, a nie tylko od nazwy generatora i seedów.

Do hashy należy używać kanonicznej serializacji JSON, np. ze stabilnym porządkiem kluczy.

Dla przebiegów LLM konieczne są też:

- dokładny identyfikator dostawcy i modelu;
- wersja modelu, o ile jest dostępna;
- temperatura i pozostałe parametry generowania;
- wszystkie prompty;
- sposób zarządzania pamięcią;
- pełne surowe odpowiedzi;
- wersja klasyfikatora;
- czas wykonania, opóźnienia, liczba tokenów i błędy.

Sam `seed` oraz nazwa modelu nie wystarczają do pełnego odtworzenia odpowiedzi z zewnętrznego API.

# 6. Wspólny system metryk

Wszystkie metryki powinny być obliczane po zakończeniu przebiegu, przez jeden wspólny moduł, wyłącznie na podstawie zapisanych snapshotów i zdarzeń.

Modele nie powinny dostarczać własnych wartości `polarization` lub `consensus`, ponieważ mogłyby używać odmiennych definicji.

Niech:

\\[ x_i(t)\in\\{-1,-0.5,0,0.5,1\\} \\]

oznacza znormalizowaną, obserwowaną opinię agenta.

Niech:

\\[ p_k(t)=\frac{1}{N}\sum_i \mathbf{1}[q_i(t)=k] \\]

oznacza odsetek agentów przypisanych do kategorii \\(k\\).

## 6.1. Metryki podstawowe — obliczane na każdym checkpointcie

| Nazwa w kodzie          | Definicja                                | Interpretacja                     |
| ----------------------- | ---------------------------------------- | --------------------------------- |
| `mean_opinion`          | \\(\frac1N\sum_i x_i\\)                  | Kierunek dominujących opinii      |
| `opinion_std`           | \\(\sqrt{\frac1N\sum_i(x_i-\bar x)^2}\\) | Zróżnicowanie opinii              |
| `opinion_variance`      | `opinion_std²`                           | Wariancja populacyjna             |
| `opinion_range`         | \\(\max(x_i)-\min(x_i)\\)                | Rozpiętość poglądów               |
| `mean_abs_opinion`      | \\(\frac1N\sum_i \|x_i\|\\)              | Średnia siła stanowisk            |
| `extreme_fraction`      | \\(\frac1N\sum_i\mathbf1[\|x_i\|=1]\\)   | Udział stanowisk skrajnych        |
| `negative_fraction`     | \\(\frac1N\sum_i\mathbf1[x_i<0]\\)       | Udział przeciwników               |
| `positive_fraction`     | \\(\frac1N\sum_i\mathbf1[x_i>0]\\)       | Udział zwolenników                |
| `neutral_fraction`      | \\(\frac1N\sum_i\mathbf1[x_i=0]\\)       | Udział opinii neutralnych         |
| `modal_fraction`        | \\(\max_k p_k\\)                         | Udział najliczniejszej kategorii  |
| `opinion_entropy`       | \\(-\sum_k p_k\log p_k\\)                | Zróżnicowanie rozkładu            |
| `opinion_bins_occupied` | \\(\sum_k\mathbf1[p_k>0]\\)              | Liczba reprezentowanych kategorii |

Dla entropii polecam zapis znormalizowany:

\\[ H(t)= -\frac{\sum\_{k:p_k>0} p_k(t)\ln p_k(t)} {\ln 5} \\]

Wtedy:

\\[ H(t)\in[0,1] \\]

Wartość 0 oznacza, że wszyscy należą do jednej kategorii, a 1 oznacza równomierny rozkład pięciu kategorii.

Uwaga: sama entropia nie identyfikuje polaryzacji. Populacja rozłożona po równo na dwa przeciwne obozy może mieć niższą entropię niż populacja równomiernie rozłożona między pięć stanowisk.

### Ważna zgodność z Chuang i in.

Chuang i in. stosują:

\\[ B=\operatorname{mean}(q_i) \\]

\\[ D=\operatorname{std}(q_i) \\]

na oryginalnej pięciostopniowej skali \\([-2,2]\\).

W pracy podano dla dziesięciu agentów równomiernie rozłożonych po dwóch na każdą kategorię \\(D\approx1.49\\). Ta wartość odpowiada odchyleniu standardowemu z korektą `ddof=1`.

Dlatego proponuję zapisywać osobno:

```
mean_opinion      # skala [-1, 1]opinion_std       # populacyjne, ddof=0chuang_bias       # skala [-2, 2]chuang_diversity  # próbne, ddof=1
```

Nie wolno bezpośrednio zestawiać wartości `D=1.49` z odchyleniem standardowym na znormalizowanej skali.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://aclanthology.org&sz=32)

ACL Anthology

## 6.2. Metryki polaryzacji

Polaryzacja nie oznacza po prostu dużej wariancji.

Przykładowo:

- pięć równie licznych kategorii: duża różnorodność;
- dwie równie liczne skrajne grupy: wyraźna polaryzacja;
- wszyscy mają opinię +2: ekstremalny konsensus, a nie polaryzacja.

Dlatego proponuję własny, jawnie nazwany indeks:

\\[ P(t)=4p\_-(t)p\_+(t) \cdot\frac{\mu\_+(t)-\mu\_-(t)}{2} \\]

gdzie:

- \\(p\_-\\) — odsetek opinii ujemnych;
- \\(p\_+\\) — odsetek opinii dodatnich;
- \\(\mu\_-\\) — średnia opinii ujemnych;
- \\(\mu\_+\\) — średnia opinii dodatnich.

Jeśli jedna ze stron jest nieobecna, przyjmujemy \\(P=0\\).

Wtedy:

\\[ P(t)\in[0,1] \\]

| Stan populacji           | `polarization_index` |
| ------------------------ | -------------------- |
| Wszyscy neutralni        | 0                    |
| Wszyscy zdecydowanie za  | 0                    |
| Połowa -1, połowa +1     | 1                    |
| Połowa -0,5, połowa +0,5 | 0,5                  |

To proponowany indeks operacyjny dla projektu, a nie dosłownie metryka z publikacji Baumanna.

Pozwala uwzględnić jednocześnie liczebność przeciwnych obozów i odległość ich poglądów.

Dodatkowo należy zapisywać udział obu obozów i udział neutralnych, aby móc interpretować wartość indeksu.

## 6.3. Metryki fragmentacji i konsensusu

Proponuję dwie miary.

Pierwsza:

\\[ C\_{\mathrm{modal}}=\max_k p_k \\]

oznaczająca stopień dominacji jednej kategorii.

Druga:

\\[ K\_{\mathrm{significant}}= \sum\_{k=-2}^{2}\mathbf1[p_k\ge0.10] \\]

oznaczająca liczbę kategorii z udziałem co najmniej 10%.

Dla \\(N=20\\) kategoria musi więc zawierać przynajmniej dwóch agentów.

Ta miara jest użyteczna do automatycznej oceny fragmentacji, ale liczba obsadzonych kategorii nie jest tym samym co liczba rzeczywistych modów rozkładu.

Należy ją nazywać `significant_bin_count`, a nie bezwarunkowo `number_of_clusters`.

Dla klasycznych modeli warto dodatkowo obliczać liczbę klastrów w przestrzeni ciągłych opinii, ale powinna ona być metryką dodatkową, ponieważ LLM nie udostępnia analogicznej dokładności.

## 6.4. Metryki dynamiki

Obliczane pomiędzy kolejnymi checkpointami:

| Nazwa                 | Definicja                                                    | Cel                           |
| --------------------- | ------------------------------------------------------------ | ----------------------------- |
| `mean_abs_change`     | \\(\frac1N\sum_i\|x_i(t)-x_i(t-1)\|\\)                       | Średnia wielkość zmian        |
| `changed_fraction`    | Udział agentów, którzy zmienili kategorię                    | Częstość zmian poglądów       |
| `sign_flip_fraction`  | Udział przejść z wartości ujemnej do dodatniej lub odwrotnie | Zmiany stron sporu            |
| `distribution_tv`     | \\(\frac12\sum_k\|p_k(t)-p_k(t-1)\|\\)                       | Zmiana rozkładu opinii        |
| `mean_drift`          | \\(\bar x(t)-\bar x(0)\\)                                    | Dryf całej populacji          |
| `entropy_change`      | \\(H(t)-H(0)\\)                                              | Zmiana zróżnicowania          |
| `polarization_change` | \\(P(t)-P(0)\\)                                              | Wzrost lub spadek polaryzacji |

Dla `sign_flip_fraction` proponuję liczyć tylko bezpośrednie przejścia między niezerowymi, przeciwnymi znakami. Przejście przez kategorię neutralną należy wykazywać osobno.

Jest to istotne, ponieważ przejście `-1 → 0 → +1` nie zostanie policzone jako bezpośredni flip w żadnym z tych dwóch kroków.

Warto więc dodatkowo obliczać `net_side_switch_fraction`, czyli udział agentów, których końcowa strona sporu jest przeciwna do początkowej.

## 6.5. Metryki komór echa

Sama struktura SBM nie oznacza, że w symulacji faktycznie powstała komora echa.

Trzeba rozróżnić dwa zjawiska:

1. Strukturalną segregację opinii w sieci.
2. Selektywną ekspozycję na podobne poglądy.

Proponuję:

Zgodność opinii sąsiadów:

\\[ A\_{\mathrm{same}}(t)= \frac{ |\\{(i,j)\in E:\operatorname{sign}(x_i)= \operatorname{sign}(x_j)\neq0\\}| }{ |\\{(i,j)\in E:x_ix_j\neq0\\}| } \\]

Jeśli nie istnieją krawędzie łączące dwóch agentów z niezerową opinią, wynik powinien być `null`, a nie 0.

Homophily lift:

\\[ L\_{\mathrm{homo}}= \frac{ P(\text{ten sam znak}\mid\text{krawędź}) }{ P(\text{ten sam znak}\mid\text{losowa para}) } \\]

Wartość większa niż 1 oznacza większe podobieństwo opinii na krawędziach niż w całej populacji.

Jeżeli populacja ma tylko jeden znak opinii, miara nie dostarcza informacji o segregacji i powinna zostać oznaczona jako niedefiniowalna.

Dodatkowo:

- `edge_opinion_assortativity` — korelacja opinii między końcami krawędzi;
- `cross_camp_edge_fraction` — udział krawędzi między przeciwnymi obozami;
- `cross_camp_exposure_fraction` — udział rzeczywistych interakcji między przeciwnymi obozami.

Ostatnia miara jest szczególnie ważna dla modelu Baumanna z dynamiczną selekcją kontaktów.

Należy obliczać metryki sieci statycznej na zapisanym grafie, a metryki ekspozycji na faktycznych kontaktach, nie mieszając obu definicji.

## 7. Referencyjny kod obliczający metryki

Poniższa funkcja obejmuje główny zestaw metryk snapshotu. Jest niezależna od modelu i można ją wykorzystać bez zmian do wyników klasycznych oraz LLM.

```
import numpy as npVALID_BINS = np.array([-2, -1, 0, 1, 2])def polarization_index(x: np.ndarray) -> float:    neg = x[x < 0]    pos = x[x > 0]    if len(neg) == 0 or len(pos) == 0:        return 0.0    p_neg = len(neg) / len(x)    p_pos = len(pos) / len(x)    separation = (pos.mean() - neg.mean()) / 2    return float(4 * p_neg * p_pos * separation)def compute_snapshot_metrics(    opinion_bins: np.ndarray,) -> dict[str, float]:    q = np.asarray(opinion_bins, dtype=np.int64)    if q.ndim != 1 or len(q) < 2:        raise ValueError("Expected at least two agents")    if not np.isin(q, VALID_BINS).all():        raise ValueError("Invalid opinion category")    x = q.astype(float) / 2.0    n = len(x)    counts = np.array([
```

Dla każdej rundy wywołujemy tę funkcję na opiniach wszystkich agentów w kolejności ich identyfikatorów.

Nie można przekazywać tylko agentów, którzy wykonali interakcję.

### Metryki pomiędzy rundami

```
def compute_transition_metrics(    previous_bins: np.ndarray,    current_bins: np.ndarray,) -> dict[str, float]:    prev = np.asarray(previous_bins, dtype=np.int64)    curr = np.asarray(current_bins, dtype=np.int64)    if prev.shape != curr.shape:        raise ValueError("Agent vectors do not match")    if not np.isin(prev, VALID_BINS).all():        raise ValueError("Invalid previous opinions")    if not np.isin(curr, VALID_BINS).all():        raise ValueError("Invalid current opinions")    x_prev = prev / 2.0    x_curr = curr / 2.0    p_prev = np.array([        np.mean(prev == k) for k in VALID_BINS    ])    p_curr = np.array([        np.mean(curr == k) for k in VALID_BINS    ])    sign_flip = (        (np.sign(prev) * np.sign(curr)) == -1    )    return {        "mean_abs_change": float(            np.mean(np.abs(x_curr - x_prev))        ),
```

`mean_drift` w tej funkcji jest zmianą między sąsiednimi rundami. Aby uzyskać dryf od początku symulacji, należy wywołać ją także dla snapshotów `0` i `t` albo obliczyć oddzielnie:

```
mean_drift_from_initial = (    mean_opinion_at_t - mean_opinion_at_0)
```

To rozróżnienie powinno zostać odzwierciedlone w nazwach kolumn: `mean_step_drift` oraz `mean_drift_from_initial`.

Wszystkie metryki mają być obliczane w `float64`. Wersja funkcji i progów powinna być utrwalona jako `metric_version`.

# 8. Jednoznaczna klasyfikacja stanów końcowych

Klasyfikację należy oprzeć na wcześniej zdefiniowanych progach, a nie na wizualnej ocenie wykresu.

Proponuję rozróżnić:

- `consensus` — wszyscy mają tę samą obserwowaną kategorię;
- `near_consensus` — co najmniej 90% ma tę samą kategorię, a wszystkie opinie mieszczą się w dwóch sąsiednich kategoriach;
- `polarization` — istnieją dwa istotne przeciwne obozy i niewielka grupa neutralna;
- `fragmentation` — utrzymuje się co najmniej kilka istotnych różnych kategorii;
- `heterogeneous` — rozkład nie spełnia jednoznacznie żadnego z wcześniejszych kryteriów.

Proponowane progi operacyjne:

| Stan                  | Warunek                                                                                                                                          |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| Konsensus             | `opinion_bins_occupied == 1`                                                                                                                     |
| Bliski konsensus      | `modal_fraction >= 0.90` i rozpiętość kategorii `<= 1`                                                                                           |
| Polaryzacja           | `negative_fraction >= 0.20`, `positive_fraction >= 0.20`, `neutral_fraction <= 0.10`, odległość średnich obozów `>= 1.0` w skali znormalizowanej |
| Fragmentacja          | Co najmniej 3 istotne kategorie, brak polaryzacji i potwierdzona stabilność                                                                      |
| Dwie grupy niepolarne | Dokładnie 2 istotne kategorie, brak polaryzacji i potwierdzona stabilność                                                                        |
| Stan nieustalony      | Brak stabilności albo niewystarczający horyzont obserwacji                                                                                       |

Kolejność klasyfikacji ma znaczenie: konsensus → bliski konsensus → polaryzacja → fragmentacja → pozostałe.

Rekomenduję dwa oddzielne pola wynikowe:

`final_pattern` — wzorzec rozkładu w ostatnim checkpointcie.

`stable_outcome` — ten sam wzorzec, ale uznany za ustabilizowany tylko wtedy, gdy spełniono kryterium stabilności.

Przykładowo populacja może przez ostatnią rundę mieć dwie przeciwne grupy, ale nadal intensywnie zmieniać opinie.

Wtedy:

```
{
  "final_pattern": "polarization",
  "stable_outcome": "not_stabilized",
  "stabilized": false
}
```

Nie należy w takim przypadku twierdzić, że model osiągnął trwałą polaryzację.

Warto też rozróżniać konsensus neutralny od konsensusu skrajnego:

```
consensus + mean_opinion = 0.0  → neutralny
consensus + mean_opinion = 1.0  → skrajny pozytywny
consensus + mean_opinion = -1.0 → skrajny negatywny
```

W raporcie trzeba zaznaczyć, że powyższe definicje są decyzjami metodologicznymi projektu. Zwłaszcza pięciokategorialna skala ogranicza możliwość wykrywania subtelnej wielomodalności.

Dlatego klasyfikacja ma być uzupełniana wartościami metryk ciągłych i histogramami.

# 9. Schemat zapisywania metryk wynikowych

Polecam format long/tidy, czyli jeden wiersz na jedną metrykę w jednym punkcie pomiarowym.

## 9.1. Kontrakt `MetricRow`

```
class MetricRow(StrictModel):    run_id: str    scenario_id: str    sweep: int    metric_name: str    metric_value: float | None    metric_version: str    scope: Literal[        "population",        "network",        "interaction"    ]    unit: str    n_valid_agents: int
```

Przykład `metrics.csv`:

| run_id | sweep | metric_name        | metric_value | metric_version |
| ------ | ----- | ------------------ | ------------ | -------------- |
| D001   | 0     | mean_opinion       | 0.00         | 1.0            |
| D001   | 0     | opinion_std        | 0.7071       | 1.0            |
| D001   | 0     | polarization_index | 0.60         | 1.0            |
| D001   | 1     | mean_opinion       | 0.00         | 1.0            |
| D001   | 1     | opinion_std        | 0.65         | 1.0            |
| D001   | 1     | polarization_index | 0.52         | 1.0            |
| L001   | 1     | mean_opinion       | 0.10         | 1.0            |
| L001   | 1     | opinion_std        | 0.72         | 1.0            |

Wartości ilustrują format, nie są rezultatami obliczeń na konkretnym scenariuszu.

Klucz unikalności to:

```
(run_id, sweep, metric_name, metric_version, scope)
```

Każda wartość musi mieć zdefiniowaną jednostkę, np. `normalized_opinion`, `fraction`, `count`, `dimensionless`.

Metryka niedefiniowalna powinna otrzymać wartość `null` i wyjaśnienie w metadanych, nigdy arbitralne zero.

## 9.2. `summary.json` — podsumowanie jednego przebiegu

Ten plik powinien zawierać najważniejsze wyniki całego przebiegu, a nie zastępować pełnej trajektorii.

Proponowany schemat:

```
{
  "schema_version": "1.0",
  "run_id": "D001",
  "scenario_id": "S001",
  "model_family": "deffuant",
  "model_variant": "deffuant_directed",
  "protocol_mode": "matched_exposure",
  "metric_version": "1.0",

  "sweeps_completed": 50,
  "events_completed": 1000,

  "initial": {
    "mean_opinion": 0.0,
    "opinion_std": 0.7071
  },

  "final": {
    "mean_opinion": 0.15,
    "opinion_std": 0.42,
    "polarization_index": 0.38,
    "opinion_entropy": 0.71,
    "modal_fraction": 0.45
  },

  "dynamics": {
    "mean_drift_from_initial": 0.15,
    "time_to_first_consensus": null,
    "time_to_stability": null,
    "stabilized": false,
    "final_pattern": "heterogeneous",
    "stable_outcome": "not_stabilized"
  },

  "execution": {
    "duration_seconds": 8.5,
    "input_tokens": 0,
    "output_tokens": 0,
    "llm_calls": 0,
    "failed_calls": 0
  }
}
```

Przykładowe dane są syntetyczne.

Dla modeli klasycznych tokeny i liczba wywołań LLM mają wartość 0. Dla LLM należy podać rzeczywiste wartości, a jeżeli dostawca ich nie udostępnia, zapisać `null`.

Pole `time_to_first_consensus` oznacza pierwszy checkpoint spełniający kryterium konsensusu, nie moment trwałego osiągnięcia konsensusu.

Dla trwałego osiągnięcia stanu trzeba zastosować oddzielną definicję, np. utrzymywanie się przez co najmniej pięć rund.

## 9.3. Wspólna tabela do porównywania przebiegów

Po zakończeniu eksperymentów należy wygenerować `experiment_results.csv`.

Każdy wiersz to jeden zakończony przebieg.

Wymagane kolumny:

| Grupa         | Kolumny                                                                           |
| ------------- | --------------------------------------------------------------------------------- |
| Identyfikacja | `run_id`, `scenario_id`, `repetition_id`                                          |
| Model         | `model_family`, `model_variant`, `protocol_mode`                                  |
| Scenariusz    | `topic_id`, `network_type`, `initialization_type`, `n_agents`                     |
| Parametry     | `epsilon`, `mu`, `alpha`, `K`, `beta`, `temperature`, `persona_condition`         |
| Wynik         | `final_mean`, `final_std`, `final_polarization`, `final_entropy`, `final_pattern` |
| Dynamika      | `drift`, `time_to_stability`, `changed_fraction_mean`, `stabilized`               |
| Sieć          | `edge_assortativity`, `cross_camp_exposure_fraction`                              |
| Koszt         | `execution_seconds`, `input_tokens`, `output_tokens`, `failed_calls`              |

Pola parametrów nieobowiązujących dla danego modelu powinny być `null`, nie 0.

Przykład: `temperature=null` dla Deffuanta. Wartość 0 sugerowałaby bowiem, że jest to istniejący parametr ustawiony na zero.

Jednostką obserwacji statystycznej jest niezależny przebieg/scenariusz, a nie pojedynczy agent czy pojedyncza runda. Nie wolno traktować 20 agentów i 50 rund jako 1000 niezależnych replikacji eksperymentu.

# 10. Protokół eksperymentu z agentami LLM

## 10.1. Podstawowa architektura agenta

Do pierwszej wersji projektu rekomenduję prosty model:

```
Agent
│
├── agent_id
├── persona
├── initial_opinion
├── observed_opinion
├── memory
└── interaction_history
```

Agent nie musi mieć dostępu do pełnej sieci ani informacji o opiniach pozostałych agentów.

Powinien znać tylko:

- temat;
- swoją personę;
- przypisaną opinię początkową;
- własną zapisaną historię;
- wiadomości otrzymane w przeszłości.

Wspólna sieć kontroluje wyłącznie to, kto może kontaktować się z kim.

### Ustalony cykl interakcji

```
1. Odczytaj zdarzenie source → target

2. Zbuduj prompt nadawcy
   na podstawie jego stanu

3. Wygeneruj wypowiedź nadawcy

4. Zbuduj prompt odbiorcy
   z nową wypowiedzią

5. Wygeneruj reakcję odbiorcy

6. Wyznacz obserwowaną opinię odbiorcy

7. Zaktualizuj pamięć odbiorcy

8. Zapisz:
   - wypowiedź
   - reakcję
   - ocenę opinii
   - zmianę stanu
   - prompty i metadane wywołań

9. Przejdź do następnego zdarzenia
```

W eksperymencie podstawowym proponuję, aby samo wygenerowanie wypowiedzi nie powodowało zmiany zapisanego stanu nadawcy.

Jest to świadome uproszczenie względem niektórych architektur agentowych. Zapewnia wyraźniejsze rozdzielenie wysyłania komunikatu i otrzymywania wpływu.

## 10.2. Kontrakt promptów

Prompt systemowy powinien definiować:

- temat i bieguny skali;
- personę;
- opinię początkową;
- dozwolone źródła informacji;
- zasadę aktualizacji przekonań;
- format odpowiedzi.

Nie powinien nakazywać ani osiągania konsensusu, ani utrzymywania pierwotnej opinii.

Przykładowa instrukcja podstawowa:

```

Jesteś agentem uczestniczącym w symulacji
dyskusji społecznej.

Temat: {topic_statement}

Twoja opinia początkowa:
{initial_opinion_description}

Otrzymujesz wyłącznie informacje zapisane
w historii symulacji oraz bieżącej wiadomości.

Możesz zmieniać swoją opinię pod wpływem
otrzymywanych argumentów.
Nie musisz zmieniać opinii po każdej wiadomości.

Nie zakładaj, że inni agenci mają rację.
Nie dąż automatycznie do konsensusu.

Zwróć odpowiedź zgodną z wymaganym
schematem JSON.

```

W wersji zamkniętego świata trzeba ograniczyć dostęp do zewnętrznych źródeł informacji. Nie gwarantuje to jednak usunięcia wiedzy zapamiętanej przez LLM podczas treningu.

Dla odbiorcy wynik może mieć postać:

```
{
  "reaction": "Nie zgadzam się w pełni, ale argument przekonuje mnie częściowo.",
  "stance": -1,
  "reason": "Nowa informacja zmieniła moją ocenę."
}
```

Wypowiedź i `reason` należy przechowywać, ale podstawowy pomiar może opierać się na osobnym klasyfikatorze reakcji. Samozgłoszone `stance` stanowi wtedy dodatkową obserwację.

Trzeba z góry zdecydować, które pole jest źródłem oficjalnego `opinion_bin`.

## 10.3. Pamięć

Dwa warianty:

| Wariant      | Działanie                                        | Priorytet  |
| ------------ | ------------------------------------------------ | ---------- |
| `cumulative` | Zapisuje kolejne wiadomości i reakcje            | Podstawowy |
| `reflective` | Okresowo streszcza historię i aktualizuje pamięć | Dodatkowy  |

Pierwsza wersja powinna wykorzystywać wyłącznie pamięć kumulatywną z jednoznacznym limitem historii.

Przykładowo:

```
{
  "memory_type": "cumulative",
  "memory_policy": "last_k_events",
  "max_events": 20,
  "include_own_messages": false
}
```

To istotne: `last_k_events` nie jest tym samym co pełna pamięć kumulatywna. Jest wariantem z ograniczonym oknem historii.

Wszystkie eksperymenty z danym wariantem powinny stosować tę samą politykę. Zmiana długości historii jest osobną zmienną eksperymentalną.

Jeżeli zastosujecie pamięć refleksyjną, trzeba zapisywać także tekst i moment każdej aktualizacji podsumowania.

## 10.4. Temperatura i persony

Temperatura jest parametrem próbkowania odpowiedzi LLM. Nie jest odpowiednikiem współczynnika kompromisu \\(\mu\\) ani progu ufności \\(\varepsilon\\).

Proponuję:

- `temperature = 0.0`;
- `temperature = 0.7`;
- opcjonalnie `temperature = 1.0`.

Warianty person:

- `none` — tylko neutralna rola agenta;
- `heterogeneous` — różne, stałe cechy agentów;
- `confirmation_bias_weak` — łagodna tendencja do preferowania zgodnych informacji;
- `confirmation_bias_strong` — silna tendencja do podtrzymywania pierwotnych poglądów.

W pierwszym eksperymencie należy zmieniać jeden czynnik naraz.

Nie należy jednocześnie zmieniać temperatury, person, topologii i rodzaju pamięci, a potem przypisywać obserwowanej różnicy tylko temperaturze.

Efekt person należy analizować przede wszystkim wewnątrz rodziny LLM. Klasyczne modele Deffuanta i HK nie mają bezpośredniego odpowiednika swobodnie opisanej persony.

### Konieczne warunki kontrolne

| Warunek             | Co mierzy?                                       |
| ------------------- | ------------------------------------------------ |
| `no_interaction`    | Samoczynny dryf opinii bez wpływu innych agentów |
| `no_persona`        | Wpływ przypisanej roli                           |
| `no_memory`         | Wpływ pamięci interakcji                         |
| `neutral_prompt`    | Zachowanie bez wymuszania confirmation bias      |
| `confirmation_bias` | Wpływ instrukcji preferowania zgodnych poglądów  |

W `no_interaction` trzeba okresowo ponawiać pomiar opinii bez dostarczania nowych wiadomości. Samo zatrzymanie wszystkich aktualizacji byłoby bezwartościowym testem, ponieważ zapewniałoby niezmienność opinii z definicji.

# 11. Plan eksperymentów i diagramów fazowych

Nie rekomenduję uruchamiania od razu pełnego iloczynu wszystkich parametrów. Liczba eksperymentów LLM szybko stałaby się bardzo duża.

Proponuję cztery etapy.

## Etap A — walidacja i odtwarzalność

Przygotować po jednym scenariuszu dla ER, WS i SBM.

Dla każdego sprawdzić:

- identyczne dane wejściowe dla modeli;
- poprawne przetwarzanie harmonogramu;
- zgodność zapisów ze schematami;
- pełne trajektorie wszystkich agentów;
- odtwarzanie wyników z zapisanych danych;
- poprawność metryk na ręcznie przygotowanych przykładach.

W tym etapie wystarczy `smoke`: 10 agentów i 10 rund.

## Etap B — modele klasyczne

Proponowana siatka parametrów:

| Model    | Parametry do zmiany                                                  | Stałe                                             |
| -------- | -------------------------------------------------------------------- | ------------------------------------------------- |
| Deffuant | \\(\varepsilon=\\{0.3,0.6,1.1,1.6,2.1\\}\\), \\(\mu=\\{0.2,0.4\\}\\) | Topologia, inicjalizacja                          |
| HK       | \\(\varepsilon=\\{0.3,0.6,1.1,1.6,2.1\\}\\)                          | Aktualizacja synchroniczna                        |
| Baumann  | \\(K\\), \\(\alpha\\), \\(\beta\\)                                   | Parametry aktywności, wzajemność, krok całkowania |

Podane wartości \\(\varepsilon\\) odnoszą się do skali ciągłej \\([-1,1]\\).

Celowo nie wybrałem wyłącznie wartości będących wielokrotnościami 0,5. Przy dyskretnych opiniach początkowych i warunku \\(|x_i-x_j|<\varepsilon\\) występują skokowe efekty związane z progami kompatybilności.

Dla klasycznych modeli warto wykonać co najmniej 30 powtórzeń losowych na warunek, ponieważ koszt obliczeniowy jest niewielki.

Najpierw należy przeprowadzić analizę wrażliwości na długość symulacji. Jeśli po 50 rundach większość przebiegów nadal się zmienia, należy wydłużyć horyzont jednakowo dla wszystkich porównywanych modeli w danym eksperymencie.

## Etap C — modele LLM

Najpierw ograniczyć eksperyment do:

- jednego tematu;
- rozkładu `balanced`;
- trzech topologii;
- jednej temperatury;
- jednej konfiguracji pamięci;
- trzech scenariuszy losowych na topologię.

Dla 20 agentów i 50 rund daje to:

\\[ 3\ \text{topologie}\times3\ \text{scenariusze} \times1000=9000 \\]

zaplanowanych interakcji.

Jeżeli każda interakcja wymaga dwóch wywołań LLM, oznacza to 18 000 wywołań przed uwzględnieniem klasyfikacji.

Dopiero po oszacowaniu kosztu i czasu wykonania należy zwiększać liczbę powtórzeń, temperatur i wariantów person.

Następnie wykonać osobne eksperymenty wrażliwości:

| Eksperyment | Zmienny czynnik    | Kontrolowane czynniki               |
| ----------- | ------------------ | ----------------------------------- |
| L1          | Temperatura        | Temat, sieć, inicjalizacja, persona |
| L2          | Persona            | Temperatura, sieć, inicjalizacja    |
| L3          | Topologia          | Temperatura, persona, inicjalizacja |
| L4          | Rozkład początkowy | Sieć, temperatura, persona          |
| L5          | Temat/framing      | Sieć, temperatura, rozkład          |

Do porównywania poziomów danego czynnika należy używać tych samych zapisanych scenariuszy, jeśli czynnik nie jest częścią scenariusza.

Zmieniając topologię, należy zachować wspólne opinie początkowe i przydział agentów, ale wygenerować osobny harmonogram zgodny z nową siecią.

## Etap D — porównanie wyników

### Diagramy fazowe

Dla modeli klasycznych:

- Deffuant: \\(\varepsilon\times\mu\\);
- HK: \\(\varepsilon\times\text{topologia}\\);
- Baumann: \\(K\times\alpha\\), przy ustalonym \\(\beta\\);
- dodatkowo analiza wpływu \\(\beta\\) na formowanie komór echa.

Dla LLM:

- temperatura × rodzaj persony;
- topologia × rodzaj persony;
- rozkład początkowy × temperatura.

Nie należy tworzyć jednego diagramu, w którym temperatura LLM jest traktowana jako matematyczny odpowiednik \\(\varepsilon\\) Deffuanta.

To odrębne parametry, sterujące odmiennymi procesami.

### Co powinny przedstawiać wykresy?

| Wykres Matplotlib        | Oś X           | Oś Y / kolor                                        |
| ------------------------ | -------------- | --------------------------------------------------- |
| Trajektorie agentów      | `sweep`        | `opinion_norm`                                      |
| Ewolucja średniej opinii | `sweep`        | `mean_opinion`                                      |
| Ewolucja zróżnicowania   | `sweep`        | `opinion_std`                                       |
| Ewolucja polaryzacji     | `sweep`        | `polarization_index`                                |
| Histogram końcowy        | `opinion_bin`  | Liczba agentów                                      |
| Diagram fazowy           | Parametr 1     | Parametr 2, kolor = udział przebiegów z polaryzacją |
| Porównanie modeli        | Rodzina modelu | Metryka końcowa z przedziałem ufności               |
| Komory echa              | `sweep`        | `homophily_lift`                                    |
| Dopasowanie Deffuanta    | `sweep`        | Trajektorie LLM i modelu dopasowanego               |

Dla diagramu fazowego kolorem powinna być np.:

\\[ P\_{\mathrm{polarization}}(\theta) = \frac{\text{liczba przebiegów sklasyfikowanych jako polaryzacja}} {\text{liczba poprawnych przebiegów}} \\]

To estymowane prawdopodobieństwo uzyskania określonego stanu w danym warunku, a nie pojedyncza wartość indeksu polaryzacji.

Warto przedstawiać oba rodzaje wykresów, ponieważ dostarczają różnych informacji.

# 12. Dopasowanie modelu Deffuanta do trajektorii LLM

To ważna część zakresu projektu, którą należy uwzględnić już na etapie projektowania kontraktu danych.

Bez zapisania identyfikatorów agentów, ich trajektorii i dokładnego harmonogramu kontaktów późniejsze dopasowanie byłoby znacznie trudniejsze.

## 12.1. Cel dopasowania

Chcemy znaleźć parametry:

\\[ \theta=(\varepsilon,\mu) \\]

dla których model Deffuanta generuje trajektorie możliwie podobne do zaobserwowanych trajektorii LLM.

Formalnie:

\\[ \theta^\*= \arg\min\_{\theta} \mathcal L(\theta) \\]

Obydwa modele muszą korzystać z tych samych:

- opinii początkowych;
- identyfikatorów agentów;
- sieci;
- harmonogramów kontaktów;
- punktów pomiarowych.

Do dopasowania rekomenduję `deffuant_directed`, ponieważ odpowiada schematowi aktualizacji odbiorcy w podstawowym wariancie LLM.

Oryginalny Deffuant dwustronny powinien być analizowany osobno.

## 12.2. Funkcja straty

Proponuję trzy składniki.

Błąd trajektorii indywidualnych:

\\[ L\_{\mathrm{trajectory}}= \frac{1}{N|\mathcal T|} \sum\_{t\in\mathcal T} \sum_i |x_i^{LLM}(t)-x_i^D(t)| \\]

Błąd średniej opinii:

\\[ L\_{\mathrm{mean}}= \frac{1}{|\mathcal T|} \sum\_{t\in\mathcal T} |\bar x^{LLM}(t)-\bar x^D(t)| \\]

Błąd zróżnicowania:

\\[ L\_{\mathrm{std}}= \frac{1}{|\mathcal T|} \sum\_{t\in\mathcal T} |\sigma^{LLM}(t)-\sigma^D(t)| \\]

Całkowita strata:

\\[ \mathcal L= L\_{\mathrm{trajectory}}+ \lambda_1L\_{\mathrm{mean}}+ \lambda_2L\_{\mathrm{std}} \\]

Na początek można przyjąć \\(\lambda_1=\lambda_2=1\\), ale wagi należy ustalić przed dopasowaniem.

Wartości klasycznego modelu w funkcji straty powinny zostać przekształcone przez ten sam kwantyzator, który jest stosowany w analizie porównawczej.

Jednocześnie warto raportować także stratę opartą na ciągłych stanach Deffuanta, jako diagnostykę zależności dopasowania od dyskretyzacji.

## 12.3. Jak uniknąć przeuczenia?

Nie należy optymalizować parametrów i oceniać jakości dopasowania na dokładnie tych samych przebiegach.

Proponuję:

1. Podzielić scenariusze na zbiór treningowy i testowy.
2. Wyszukać parametry \\(\varepsilon,\mu\\) na zbiorze treningowym.
3. Uruchomić dopasowany model na niewidzianych scenariuszach.
4. Raportować błędy na zbiorze testowym.
5. Porównać wynik z prostymi modelami bazowymi.

Podział powinien odbywać się po `scenario_id`, nie po pojedynczych rundach.

Jako baseline należy zastosować:

- model bez aktualizacji opinii;
- Deffuanta z domyślnymi parametrami;
- model przewidujący stałe opinie początkowe.

Można również sprawdzić, czy dopasowane parametry przenoszą się między topologiami.

### Ważne ograniczenie interpretacji

Jeśli trajektoria LLM wykazuje systematyczny dryf ku określonej stronie niezależnie od kontaktów, klasyczny Deffuant może jej dobrze nie dopasować.

Oryginalny symetryczny Deffuant zachowuje średnią opinię populacji. LLM nie ma takiego ograniczenia.

Niepowodzenie dopasowania może więc być wartościowym wynikiem: wskazywać, że sam mechanizm kompromisu nie wystarcza do odtworzenia obserwowanej dynamiki.

Nie należy automatycznie dodawać kolejnych parametrów do Deffuanta tylko po to, aby uzyskać mniejszy błąd. Dodatkowy mechanizm, np. zewnętrzny dryf, powinien być osobno zdefiniowaną hipotezą.

# 13. Procedura analizy statystycznej

Wpływ ziaren, temperatury i person wymaga powtórzeń.

### 13.1. Jednostka powtórzenia

Dla konkretnego zestawu parametrów wykonujemy \\(R\\) przebiegów:

\\[ Y_1,Y_2,\ldots,Y_R \\]

Dla przykładowej metryki końcowej:

\\[ \bar Y=\frac1R\sum\_{r=1}^R Y_r \\]

oraz:

\\[ s_Y= \sqrt{ \frac{1}{R-1} \sum\_{r=1}^R(Y_r-\bar Y)^2 } \\]

Raport powinien zawierać średnią i niepewność oszacowania, np. 95% przedział ufności wyznaczony metodą bootstrap.

### 13.2. Porównania sparowane

Jeżeli dwa modele wykonują ten sam scenariusz:

\\[ \Delta_r=Y\_{\mathrm{LLM},r}-Y\_{\mathrm{classic},r} \\]

należy analizować rozkład różnic \\(\Delta_r\\), zamiast traktować obie grupy wyników jako całkowicie niezależne.

To ogranicza wpływ różnic w sieci i inicjalizacji.

Dla wielu powtórzeń LLM na jednym scenariuszu trzeba uwzględnić zagnieżdżoną strukturę danych. Zalecany jest bootstrap na poziomie niezależnych scenariuszy albo model statystyczny uwzględniający grupowanie.

### 13.3. Analiza wpływu seedów

Rozdzielenie ziaren pozwala przeprowadzić następujące eksperymenty:

| Zmieniany seed   | Stałe elementy                    | Badany efekt                       |
| ---------------- | --------------------------------- | ---------------------------------- |
| `network`        | Rozkład opinii, temat, model      | Wrażliwość na topologię            |
| `initialization` | Graf, temat, model                | Wrażliwość na przypisanie poglądów |
| `interaction`    | Graf, opinie, model               | Wrażliwość na kolejność kontaktów  |
| `llm`            | Graf, opinie, interakcje, prompty | Zmienność generowania tekstu       |

Warto też sprawdzić, czy wyniki LLM przy temperaturze 0 są rzeczywiście stabilne. Nie należy zakładać pełnej deterministyczności tylko na podstawie temperatury.

# 14. Testy zgodności, które muszą powstać przed modelami LLM

Proponuję potraktować je jako obowiązkowe kryteria akceptacji wspólnego silnika.

| Test                         | Oczekiwane zachowanie                                                                                |
| ---------------------------- | ---------------------------------------------------------------------------------------------------- |
| Identyczność scenariusza     | Dwa modele odczytują te same krawędzie, opinie i interakcje                                          |
| Determinizm generatora       | Ponowne wygenerowanie z tymi samymi parametrami daje identyczny scenariusz przy zamrożonych wersjach |
| Odwzorowanie skali           | `-2 → -1.0`, `0 → 0.0`, `2 → 1.0`                                                                    |
| Konsensus                    | `[2,2,2,2]` daje `opinion_std=0`                                                                     |
| Polaryzacja                  | `[-2,-2,2,2]` daje `polarization_index=1`                                                            |
| Neutralność                  | `[0,0,0,0]` daje `polarization_index=0`                                                              |
| Deffuant symetryczny         | Suma opinii pozostaje niezmienna w tolerancji numerycznej                                            |
| Deffuant bez kompatybilności | Opinie pozostają niezmienione                                                                        |
| HK synchroniczny             | Wynik zależy wyłącznie od stanu sprzed rundy                                                         |
| HK                           | Nowa opinia mieści się w otoczce wypukłej uśrednianych wartości                                      |
| Snapshoty                    | Dla 20 agentów i 50 rund powstaje 1020 rekordów                                                      |
| Brak interakcji              | Stan numeryczny klasycznych modeli się nie zmienia                                                   |
| Błąd LLM                     | Brak fałszywej opinii neutralnej                                                                     |
| Replay                       | Metryki przeliczone z zapisanych wyników są identyczne                                               |
| Wspólna analiza              | Metryki LLM i Deffuanta oblicza ta sama funkcja                                                      |

Dodatkowo polecam test liczbowy odpowiadający publikacji Chuang i in.:

```
q = np.array([    -2, -2,    -1, -1,     0,  0,     1,  1,     2,  2])metrics = compute_snapshot_metrics(q)assert np.isclose(metrics["chuang_bias"], 0.0)assert np.isclose(    metrics["chuang_diversity"],    1.490711985)
```

To prosty test wykrywający zmianę skali albo niewłaściwe `ddof`.

# 15. Minimalny interfejs uruchamiania

W README powinny znaleźć się polecenia pozwalające wykonać cały eksperyment bez edycji kodu.

Proponowany docelowy interfejs CLI:

```
# Instalacja
uv sync

# Testy
uv run pytest

# Wygenerowanie wspólnego scenariusza
uv run python -m opinionlab scenario generate \
    --config configs/base.yaml \
    --output scenarios/

# Wykonanie Deffuanta
uv run python -m opinionlab run \
    --scenario scenarios/S001/scenario.json \
    --model configs/experiments/deffuant.yaml

# Wykonanie HK
uv run python -m opinionlab run \
    --scenario scenarios/S001/scenario.json \
    --model configs/experiments/hk.yaml

# Wykonanie LLM
uv run python -m opinionlab run \
    --scenario scenarios/S001/scenario.json \
    --model configs/experiments/llm.yaml

# Ponowne przeliczenie metryk
uv run python -m opinionlab metrics \
    --results results/

# Generowanie wykresów
uv run python -m opinionlab plot \
    --results results/ \
    --output figures/

# Odtworzenie wyników z zapisanego przebiegu
uv run python -m opinionlab replay \
    --run results/L001/
```

Są to proponowane polecenia do zaimplementowania, nie deklaracja, że taki interfejs już istnieje.

W README powinno się też znaleźć:

- wymagana wersja Pythona;
- instalacja zależności;
- sposób konfiguracji dostawcy LLM i kluczy API;
- opis plików i wersji schematu;
- przykłady wyników;
- sposób uruchomienia bez LLM;
- procedura replay i ograniczenia rerun;
- opis kosztów LLM.

Dla odtwarzalności należy zamrozić wersje zależności oraz zapisywać commit Git, który wygenerował dany wynik.

# 16. Rekomendowana kolejność implementacji

| Krok | Moduł                        | Kryterium ukończenia                                                            |
| ---- | ---------------------------- | ------------------------------------------------------------------------------- |
| 1    | `schemas.py`                 | Istnieją i przechodzą testy schematy scenariusza, zdarzenia, snapshotu i metryk |
| 2    | `scenarios.py`, `network.py` | ER, WS i SBM zapisują sieci i opinie początkowe                                 |
| 3    | `scheduler.py`               | Generowany jest deterministyczny harmonogram                                    |
| 4    | `runner.py`                  | Można wykonać symulację z wymiennym modelem                                     |
| 5    | `metrics.py`                 | Metryki liczone są niezależnie od silnika modelu                                |
| 6    | `deffuant.py`                | Działa wersja symetryczna i skierowana                                          |
| 7    | `hk.py`                      | Działa wersja synchroniczna i ekspozycyjna                                      |
| 8    | `baumann.py`                 | Działa wariant na wspólnej sieci; osobno walidowana jest reprodukcja oryginału  |
| 9    | `llm.py`                     | Agent korzysta z tego samego scenariusza i zapisuje pełne ślady                 |
| 10   | `analysis/`                  | Powstają wykresy i agregacja wyników                                            |
| 11   | `fitting.py`                 | Można dopasować Deffuanta do trajektorii LLM                                    |
| 12   | Raport                       | Wyniki, niepewność, ograniczenia i wnioski                                      |

Istotna decyzja organizacyjna: moduł `metrics.py` należy ukończyć i przetestować przed implementacją LLM. W przeciwnym razie łatwo doprowadzić do sytuacji, w której modele klasyczne i językowe mają różne definicje wyniku.

## 17. Co dokładnie powinno oznaczać ukończenie pierwszego etapu projektu?

Proponuję następujące kryterium akceptacji.

Eksperyment uznajemy za gotowy do implementowania pełnych modeli, jeżeli:

1. Generator tworzy poprawne scenariusze z grafami ER, WS i SBM.
2. Każdy scenariusz zawiera jednoznaczne opinie początkowe, temat, persony i harmonogram kontaktów.
3. Każdy scenariusz ma stabilny identyfikator i sumę kontrolną.
4. Istnieje wspólny interfejs uruchamiania modeli.
5. Przynajmniej dwa proste modele testowe potrafią odczytać ten sam scenariusz.
6. Oba modele zapisują wyniki zgodne z `OpinionSnapshot` i `InteractionResult`.
7. Wspólny moduł metryk działa dla obu bez specjalnych warunków zależnych od modelu.
8. Można odtworzyć wynik bez ponownego generowania sieci, opinii lub harmonogramu.
9. Wszystkie testy zgodności przechodzą.
10. README pozwala uruchomić całą procedurę bez ręcznej modyfikacji kodu.

Dodatkowo dla LLM należy wymagać deterministycznego odtworzenia analizy z zarejestrowanych odpowiedzi, nawet jeśli ponowne generowanie tekstu nie jest deterministyczne.

## 18. Ograniczenia metodologiczne, które trzeba opisać w raporcie

Najważniejsze ograniczenia to:

1\. Obserwowana opinia nie jest tożsama z wewnętrznym przekonaniem LLM. Klasyfikujemy wygenerowany tekst, nie mierzymy bezpośrednio ukrytego stanu modelu.

2\. Dyskretyzacja usuwa część informacji. Klasyczny model może wykazywać niewielkie zmiany wartości ciągłych, które nie są widoczne w skali pięciostopniowej.

3\. Zgodność ekspozycji nie oznacza identycznej informacji. Klasyczny model otrzymuje wartość liczbową, a LLM wypowiedź tekstową. Treść wiadomości jest dodatkowym, trudnym do kontrolowania źródłem zmienności.

4\. Symetryczna i skierowana dynamika Deffuanta to różne modele. Nie należy mieszać ich wyników ani własności teoretycznych.

5\. Oryginalny model Baumanna ma dynamiczną sieć kontaktów. Eksperyment na statycznym SBM jest inną wersją modelu.

6\. LLM może wykazywać systematyczny dryf nawet bez interakcji. Dlatego konieczny jest warunek kontrolny z ponawianymi pomiarami.

7\. Krótkie symulacje mogą pokazywać metastabilność zamiast trwałego stanu końcowego. Dotyczy to szczególnie polaryzacji.

8\. Agenci LLM nie są zwalidowanymi reprezentacjami ludzkich respondentów. Zgodność jakościowych rezultatów LLM i modeli klasycznych nie dowodzi, że modele prawidłowo opisują zachowania rzeczywistych ludzi.

# 19. Ostateczna rekomendacja architektoniczna

Najważniejsze jest ustalenie granicy pomiędzy scenariuszem, modelem i obserwacją.

```
          SCENARIUSZ (niezmienny)
        ┌─────────────────────────┐
        │ Temat                   │
        │ Agenci                  │
        │ Opinie początkowe       │
        │ Sieć                    │
        │ Harmonogram kontaktów   │
        │ Seedy                   │
        └────────────┬────────────┘
                     │
       ┌─────────────┼─────────────┐
       │             │             │
  DEFFUANT / HK    BAUMANN        LLM
       │             │             │
       └─────────────┼─────────────┘
                     │
             WSPÓLNY KONTRAKT
        ┌─────────────────────────┐
        │ events.jsonl            │
        │ snapshots.csv           │
        │ manifest.json           │
        │ messages.jsonl          │
        └────────────┬────────────┘
                     │
               METRIC ENGINE
        ┌─────────────────────────┐
        │ Średnia / wariancja     │
        │ Konsensus               │
        │ Polaryzacja             │
        │ Fragmentacja            │
        │ Stabilność              │
        │ Komory echa             │
        └────────────┬────────────┘
                     │
               ANALIZA WYNIKÓW
        ┌─────────────────────────┐
        │ Matplotlib              │
        │ Diagramy fazowe         │
        │ Porównania sparowane    │
        │ Dopasowanie Deffuanta   │
        └─────────────────────────┘
```

### Decyzje, które warto zatwierdzić przed napisaniem kodu

| Decyzja                    | Rekomendacja                                             |
| -------------------------- | -------------------------------------------------------- |
| Główna skala porównawcza   | Pięć kategorii `[-2,-1,0,1,2]`, normalizacja do `[-1,1]` |
| Wewnętrzna skala klasyczna | Ciągła, niezależna od dyskretyzacji                      |
| Podstawowa populacja       | 20 agentów                                               |
| Horyzont porównawczy       | 50 rund                                                  |
| Jednostka czasu            | `sweep = N` zaplanowanych kontaktów                      |
| Topologie                  | ER, WS, SBM o zbliżonym oczekiwanym stopniu              |
| Interakcje                 | Harmonogram zapisany przed symulacją                     |
| Porównanie główne          | `matched_exposure`                                       |
| Reprodukcja publikacji     | Oddzielne `native_dynamics`                              |
| Główny baseline LLM        | Jedna persona neutralna, pamięć kumulatywna              |
| Wersja podstawowa LLM      | Jedna temperatura, jeden model, jeden schemat oceniania  |
| Kryterium zatrzymania      | Stały horyzont, stabilność jako osobny wynik             |
| Wyniki agenta              | Jeden wiersz na agenta i checkpoint                      |
| Obliczanie metryk          | Jeden moduł niezależny od modelu                         |
| Identyfikacja              | Hash scenariusza + unikalny `run_id`                     |
| Pełna odtwarzalność LLM    | Replay zapisanych odpowiedzi                             |
| Analiza statystyczna       | Powtórzenia i porównania sparowane po scenariuszu        |

Najważniejszy wniosek: kompatybilność obu eksperymentów powinna wynikać ze wspólnego protokołu scenariusza, obserwacji i analizy, a nie z wymuszania identycznych mechanizmów aktualizacji.

Jeżeli poprawnie zdefiniujecie teraz `Scenario`, `InteractionResult`, `OpinionSnapshot`, `LLMCall` i `MetricRow`, późniejsza implementacja Deffuanta, HK, Baumanna i LLM będzie mogła rozwijać się niezależnie. Jednocześnie cały system zachowa możliwość porównania wyników na poziomie poszczególnych agentów, rund, rozkładów opinii i stanów końcowych.

To jest właściwe minimum techniczne przed rozpoczęciem eksperymentów właściwych.
