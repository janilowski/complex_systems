# Handel w niedziele. Pilotaż Luny

We wrześniu 2016 r. CBOS pytał o proponowany zakaz handlu w niedziele z wyjątkami.
W pełnej próbie 981 osób ważone poparcie wynosiło 61,0%. Do symulacji wybraliśmy
20 profili z tej fali. Luna otrzymała uogólniony profil i pytanie. Odpowiedź
respondenta służyła wyłącznie do porównania po pomiarze. [Źródło i dobór próby](../../scenarios/poland/rds.md)

| Odpowiedź | CBOS, wybrane 20 osób | Luna przed rozmowami | Luna po 100 rozmowach |
|---|---:|---:|---:|
| Za zakazem | 12 | 13 | 13 |
| Przeciw | 7 | 7 | 7 |
| Brak zdania | 1 | 0 | 0 |

Model odtworzył kierunek odpowiedzi 7 z 12 zwolenników i 2 z 7 przeciwników.
Profil osoby bez zdania ocenił dodatnio. Łączna zgodność wyniosła **9/20 (45%)**.
Przypisanie wszystkim najczęstszej odpowiedzi „za” dałoby **12/20 (60%)**.
Przy tej wielkości panelu jedna osoba odpowiada pięciu punktom procentowym.

W 100 rozmowach każda z 20 osób wystąpiła jako słuchacz. W 45 rozmowach strony
miały przeciwne stanowiska. W 25 z nich słuchał przeciwnik zakazu, w 20 zwolennik.
Żadna z ocen nie zmieniła się nawet o 0,01. Po piątej rundzie zadziałał ustalony
wcześniej warunek zatrzymania. Sondaż mierzył odpowiedzi przed rozmowami. Dynamikę
rozmów obserwujemy wyłącznie w symulacji.

## Przebieg i odtworzenie

Jeden przebieg `gpt-6-luna` z 2 grudnia 2026 r., `medium`, ślepy start, najwyżej
1000 kontaktów, okno 100. Wykonano 222 wywołania w 5 min 54 s. Model zużył
182 698 tokenów wejścia i 16 960 wyjścia. Koszt według raportów użycia wyniósł
0,0283913 USD, łącznie 1,338247425 USD w dotychczasowym rejestrze Luny.

[Wykres ocen](luna.png) · [Macierz odpowiedzi](luna-readout.json) · [Miary według rund](luna-metrics.csv) · [Archiwum przebiegu](luna.tar.gz)

Poniższe polecenia odczytują archiwum lokalnie. Odtworzone z dziennika
`snapshots.csv`, `trajectory.csv` i `updates.jsonl` były bajtowo identyczne
z eksportem oryginalnego przebiegu.

```sh
mkdir -p runs/analiza-handlu
tar -xzf results/poland-sunday/luna.tar.gz -C runs/analiza-handlu
uv run --locked python scenarios/poland/readout.py runs/analiza-handlu/luna
```
