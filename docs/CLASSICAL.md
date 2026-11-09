# Pilotaż modeli klasycznych (#3)

![Trajektorie opinii 20 agentów](pilot.png)

W tym przebiegu HK tworzy dwie grupy: 16 agentów blisko −0,43 i 4 blisko +0,80.
Deffuant nadal się zmienia. U Baumanna wszyscy przechodzą na ujemną stronę,
ale nie osiągają jednej opinii. To jeden scenariusz, bez porównania wielu ziaren.

## Odtworzenie

Python >=3.11 i uv; obliczenia CPU, bez LLM. Użyj nowych ścieżek wynikowych.

```sh
uv sync --locked
uv run classical.py examples/classical.json runs/example
uv run --group plot plot.py runs/example docs/pilot.png
uv run python -m unittest discover -s tests -v
```

JSON zachowuje parametry, osobne ziarna, początkowe opinie, krawędzie, aktywności
i harmonogram. Trzy CSV mają wiersze = rundy (od 0), kolumny = agenci;
wartości to surowe opinie. Zapisane `scenario.json` można podać zamiast konfiguracji.
Pamięć O(N² + NT); domyślna trajektoria jednego modelu to 220 liczb.
Wejście jest zaufane, odtwarzanie wymaga tego samego kodu i zależności z `uv.lock`.
Matplotlib jest dodatkową zależnością wyłącznie dla polecenia rysowania.

## Reguły

- **Deffuant:** obie opinie ze starego stanu pary, odległość `< epsilon`;
  runda to N prób krawędzi losowanych jednostajnie ze zwracaniem.
- **HK:** synchroniczna średnia siebie i sąsiadów w odległości `<= epsilon`;
  runda to jedna aktualizacja populacji. Izolowany agent zachowuje opinię.
- **Baumann:** `dx/dt = -x + K A tanh(alpha x)`, RK4; runda to jednostka czasu ODE.
  Przy każdym `dt=0.01` agent aktywuje się z prawdopodobieństwem `a_i`, wybiera
  `m` różnych partnerów z wagami `|x_i-x_j|^-beta`; `A[j,i]=1`, wzajemność `r`.
  Macierz jest stała w kroku RK4, potem losowana ponownie. Bez normalizacji stopniem.

ER/WS/SBM ograniczają Deffuanta i HK. W konfiguracji `network` można zamienić
generator na `{"kind":"ws","n":20,"k":6,"p":0.1}` lub
`{"kind":"sbm","sizes":[10,10],"p":[[0.5,0.1],[0.1,0.5]]}`.
Baumann używa własnej sieci dynamicznej; adaptacje na statycznych grafach są odroczone.

Start: `[-1,1]`; Baumann może wyjść poza ten zakres, bez clippingu. Dla Deffuanta/HK
epsilon jest dwa razy większe niż na skali `[0,1]`. Aktywności Baumanna są potęgowe
na `[activity_min,1]`; `m=3` zamiast 10 z publikacji ogranicza koszt małego pilotażu.
`distance_floor=1e-9` reguluje równe opinie; skrajna beta może wywołać underflow wag.
`dt` musi dzielić jednostkę czasu; jego zmiana zmienia także częstość kontaktów.
Osie czasu nie są równoważne. Wspólna skala i kontrakt #2/#5 pozostają otwarte.

Źródła: [Deffuant](https://doi.org/10.1142/S0219525900000078),
[HK, BC i §4.1](https://www.jasss.org/5/3/2/2.pdf),
[Baumann, równania 1–2 i suplement I](https://arxiv.org/html/1906.12325v2#Sx1).
