# Pilotaż modeli klasycznych (#3)

![Trajektorie opinii 20 agentów](pilot.png)

W tym przebiegu HK tworzy dwie grupy: 16 agentów blisko −0,43 i 4 blisko +0,80.
Deffuant nadal się zmienia. U Baumanna wszyscy przechodzą na ujemną stronę,
ale nie osiągają jednej opinii. To jeden scenariusz, bez porównania wielu ziaren.

## Odtworzenie

Python >=3.13 i uv; obliczenia CPU, bez LLM. Użyj nowych ścieżek wynikowych.

```sh
uv sync --locked
uv run python -m opinionlab.models examples/classical.json runs/example
uv run --group plot python -m opinionlab.analysis.plots runs/example docs/pilot.png
uv run python -m unittest discover -s tests -v
```

Wspólne `Scenario`, `ModelConfig` i `OpinionSnapshot` z `opinionlab` zapisujemy
przez `write_json` / `write_csv`; wykres czyta je przez wspólny `read_csv`.
Konfiguracja używa wprost pól `Scenario` i `ModelConfig`; generator dopisuje
wylosowanych agentów, krawędzie, harmonogram i aktywności.
`scenario.json` zachowuje surowy start i oddzielne ziarna. Krawędzie i harmonogram
są też dostępne w `graph.csv` i `schedule.csv`.
Każdy model ma `model.json` i `snapshots.csv` (jeden wiersz na agenta i rundę,
łącznie 220). CSV zawiera `opinion_raw`, `opinion_bin` i `opinion_norm`.
Zapisany katalog można odtworzyć: `uv run python -m opinionlab.models runs/example runs/replay`.
Przed odtworzeniem program sprawdza skrót scenariusza.
`manifest.json` zapisuje identyfikatory, wersje, czas rozpoczęcia i zakończenia oraz status.
Wejście jest zaufane, odtwarzanie wymaga tego samego kodu i zależności z `uv.lock`.
Matplotlib jest dodatkową zależnością wyłącznie dla polecenia rysowania.

W `events.jsonl` Deffuant zapisuje jeden wiersz na parę i zwiększa licznik ekspozycji
obu agentów. HK zapisuje każdego czytanego sąsiada, a Baumann każdy skierowany kontakt
w kroku całkowania. Opinie w dzienniku pochodzą sprzed aktualizacji.
`opinion_changes_total` zlicza zmiany wartości surowej.

## Reguły

- **Deffuant:** obie opinie ze starego stanu pary, odległość `< epsilon`;
  runda to N prób krawędzi losowanych jednostajnie ze zwracaniem.
- **HK:** synchroniczna średnia siebie i sąsiadów w odległości `<= epsilon`;
  runda to jedna aktualizacja populacji. Izolowany agent zachowuje opinię.
- **Baumann:** `dx/dt = -x + K A tanh(alpha x)`, RK4; runda to jednostka czasu ODE.
  Przy każdym `dt=0.01` agent aktywuje się z prawdopodobieństwem `a_i`, wybiera
  `m` różnych partnerów z wagami `|x_i-x_j|^-beta`; `A[j,i]=1`, wzajemność `r`.
  Macierz jest stała w kroku RK4, potem losowana ponownie. Bez normalizacji stopniem.

ER/WS/SBM ograniczają Deffuanta i HK. W `scenario` ustaw `network_type` na
`WS` i `network_params` na `{"n":20,"k":6,"p":0.1}` albo `SBM` z
`{"sizes":[10,10],"p":[[0.5,0.1],[0.1,0.5]]}`.
Baumann używa własnej sieci dynamicznej; adaptacje na statycznych grafach są odroczone.

Start: `[-1,1]`; Baumann może wyjść poza ten zakres, bez clippingu. Dla Deffuanta/HK
epsilon jest dwa razy większe niż na skali `[0,1]`. Aktywności Baumanna są potęgowe
na `[activity_min,1]`; `m=3` zamiast 10 z publikacji ogranicza koszt małego pilotażu.
`distance_floor=1e-9` reguluje równe opinie; skrajna beta może wywołać underflow wag.
`dt` musi dzielić jednostkę czasu; jego zmiana zmienia także częstość kontaktów.
Osie czasu nie są równoważne. Kwantyzacja używa wspólnych progów
`[-0.75,-0.25,0.25,0.75]`, równość trafia do wyższej kategorii; `norm=bin/2`.
W trybie `native_dynamics` Deffuant korzysta z tych samych par co [pilotaż LLM](../scenarios/llm-classical.json).
HK aktualizuje całą sieć synchronicznie, a Baumann losuje własne kontakty.

Źródła: [Deffuant](https://doi.org/10.1142/S0219525900000078),
[HK, BC i §4.1](https://www.jasss.org/5/3/2/2.pdf),
[Baumann, równania 1–2 i suplement I](https://arxiv.org/html/1906.12325v2#Sx1).
