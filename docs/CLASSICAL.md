# Modele klasyczne — draft #3

Jeden skrypt, NumPy i NetworkX. Domyślnie 20 agentów i 10 rund; bez LLM,
GPU, wykresów i metryk z #4. To prototyp reguł, nie reprodukcja diagramów fazowych.

## Uruchomienie

Python >=3.11 i uv. Każdy wynik wymaga nowego katalogu; istniejących plików
scenariusza i katalogów przebiegów nie nadpisujemy.

```sh
uv sync --locked
uv run --locked classical.py prepare examples/classical.json runs/scenario.json
uv run --locked classical.py deffuant runs/scenario.json runs/deffuant
uv run --locked classical.py hk runs/scenario.json runs/hk
uv run --locked classical.py baumann runs/scenario.json runs/baumann
uv run --locked python -m unittest discover -s tests -v
```

Konfiguracja zawiera wszystkie parametry modeli. `prepare` zapisuje konkretne
opinie, krawędzie, aktywności i pary dla każdej rundy. Oddzielne ziarna sterują
siecią, opiniami, harmonogramem, aktywnościami i dynamicznymi kontaktami.
Kolejne modele czytają **ten sam** plik. Zmiana ziarna kontaktów Baumanna
nie zmienia inicjalizacji. Odtwarzalność dotyczy tego samego kodu i środowiska.

W `network` można podać parametry generatora NetworkX:

```json
{"kind": "er", "n": 20, "p": 0.3}
{"kind": "ws", "n": 20, "k": 6, "p": 0.1}
{"kind": "sbm", "sizes": [10, 10], "p": [[0.5, 0.1], [0.1, 0.5]]}
```

To trzy alternatywne obiekty, nie jeden plik JSON. Wygenerowany scenariusz można
edytować, np. ustawić ręczne `opinions`; liczba agentów i identyfikatory muszą
pozostać zgodne. Wejście jest zaufane; to nie jest pełny walidator protokołu.

## Reguły i czas

| Model | Aktualizacja | Jedna runda (`sweep`) |
| --- | --- | --- |
| Deffuant | Dwustronna, ze starego stanu pary, gdy odległość `< epsilon` | N prób par |
| HK | Synchroniczna średnia własnej opinii i sąsiadów w odległości `<= epsilon` | Jedna aktualizacja populacji |
| Baumann | `dx/dt = -x + K A tanh(alpha x)`, RK4 | Jedna jednostka czasu ODE |

Deffuant losuje krawędzie jednostajnie ze zwracaniem. Pusty graf daje puste
rundy. HK uwzględnia siebie także przy izolacji. ER/WS/SBM ograniczają kontakty
Deffuanta i HK; jest to wariant sieciowy względem pełnego mieszania.
Ustawienie ER `p=1` daje pełną populację.

Baumann **nie używa** statycznych krawędzi ani harmonogramu scenariusza.
Aktywności losujemy raz z rozkładu potęgowego na `[activity_min, 1]`.
Przy każdym kroku `dt` agent aktywuje się z prawdopodobieństwem `a_i`,
wybiera `m` różnych partnerów z wagami `|x_i-x_j|^-beta` i wpływa na nich:
`A[j,i]=1`; z prawdopodobieństwem `r` także `A[i,j]=1`. Macierz jest binarna,
stała przez cztery etapy RK4, potem odrzucana. Brak normalizacji stopniem.
`dt` musi dzielić jednostkę czasu; domyślnie 0.01, jak w suplemencie.
Zmiana `dt` zmienia również częstość losowania kontaktów, więc nie jest
wyłącznie testem dokładności integratora.

Wagi przy równych opiniach używają jawnego `distance_floor=1e-9`.
To regularyzacja numeryczna, której publikacja nie określa; przed badaniem
homofilii trzeba sprawdzić jej wpływ. Małe N i `m=3` służą pilotażowi;
w suplemencie autorzy stosują `m=10`.
Skrajne wartości beta mogą powodować underflow wag i przerwać przebieg.

Początkowe opinie są jednostajne na `[-1,1]`. Deffuant i HK zachowują zakres,
a Baumann może go przekroczyć: **nie obcinamy dynamiki**. Zmiana przedziału
Deffuanta/HK z `[0,1]` na `[-1,1]` wymaga podwojenia epsilon. Wspólne mapowanie
obserwacji LLM pozostaje do ustalenia z #2/#5; zapisujemy wyłącznie `opinion_raw`.
Równe numery rund nie oznaczają równej ekspozycji ani tego samego czasu modeli.

## Zapis i granice draftu

Każdy katalog przebiegu zawiera:

- `scenario.json`: dokładne wejście wraz z konfiguracją i ziarnami.
- `snapshots.csv`: `sweep,agent_id,opinion_raw`, stan początkowy 0 i N(T+1) rekordów.
- `contacts.jsonl`: dla Baumanna macierz kontaktów jako pary `[odbiorca,źródło]`
  przed każdym krokiem RK4; pusty plik dla pozostałych modeli.
- `manifest.json`: model, rodzaj sieci, jednostka czasu, wersje zależności,
  rewizja Git, SHA-256 skryptu, status i czas wykonania.

Snapshoty i kontakty zapisujemy strumieniowo. Nieudany przebieg pozostaje
`running`, co oznacza **niekompletny**, nie sukces. Brak wznowienia.
Pamięć: O(N² + NT) dla macierzy i zapisanego harmonogramu; wyniki nie narastają
w RAM. Nie uruchamiać dużej populacji bez oszacowania kosztu.

Branche #2 i #5 zawierają różne propozycje kontraktu, bez działającego silnika.
Ten draft wychodzi od `main` i nie kopiuje `docs/DESIGN.md`. Integracja formatu,
skali, jednostek czasu, adaptacje Baumanna na ER/WS/SBM i serie wielu ziaren
pozostają otwarte. Nie utożsamiać tych przebiegów z symulacją LLM.

Testy sprawdzają ręczne kroki, progi zaufania, synchroniczność, brak kontaktów,
kierunek wpływu i wzajemność, homofilię, brak clippingu i zbieżność RK4 na stałej
sieci. Nie dowodzą wystąpienia wszystkich reżimów w losowej populacji.

Źródła: [Deffuant i in.](https://doi.org/10.1142/S0219525900000078),
[HK, równanie BC i §4.1](https://www.jasss.org/5/3/2/2.pdf),
[Baumann i in., równania 1–2 i suplement I](https://arxiv.org/html/1906.12325v2#Sx1).
