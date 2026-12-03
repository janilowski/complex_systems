# Polska, zakaz handlu w niedziele. Luna, 3 grudnia 2026

Powtórka [przebiegu z argumentami](../poland-sunday-arguments/README.md) na tych samych 20 profilach CBOS. Zachowano prompty, sieć, kolejność par, ślepy start, kontrolę powtarzanych zdań i próg zatrzymania po 100 kontaktach bez zmiany. Maksymalnie 1000 rozmów. Luna działa w taryfie Standard z wysiłkiem rozumowania `medium`.

Zmieniono limit wyjścia z 1024 na 102400 tokenów na wywołanie oraz liczbę równocześnie prowadzonych rozmów z 1 na 4. Każda para składa się z agentów wolnych w danej grupie. Losowy ślepy start może dać inne oceny początkowe.

Identyfikator przebiegu `b5a0410e094444adaedc2ed31ea9b2a1`.

## Porównanie pierwszych 262 rozmów

| Miara | 2 grudnia, limit 1024 | 3 grudnia, limit 102 400 |
|---|---:|---:|
| Za zakazem / przeciw po ślepym starcie | 13 / 7 | 15 / 5 |
| Rozmowy ze zmianą oceny słuchacza | 97 | 86 |
| Przejścia bezpośrednio między poparciem a sprzeciwem | 0 | 0 |

Pierwsze przejście na przeciwną stronę skali w powtórce nastąpiło w rozmowie 322. Agent 5 przeszedł z +0,02 do −0,04. Poprzedni przebieg zakończył się przed tym kontaktem. Każdy wariant wykonano raz, z osobnym ślepym startem.

## Wynik po 530 rozmowach

W 126 rozmowach zmieniła się ocena słuchacza, w tym w 101 w stronę stanowiska rozmówcy. Ocenę co najmniej raz zmieniło 19 z 20 agentów. Dwie osoby przeszły od poparcia do sprzeciwu. Ostatnie zapisane stanowiska to 13 za zakazem i 7 przeciw.

W kontakcie 531 słuchacz zwrócił −0,702 przy wymaganym kroku 0,01. Dwie próby korekty zakończyły się przekroczeniem czasu oczekiwania (180 s po stronie klienta, następnie HTTP 504). Runner zakończył przebieg zgodnie z regułą trzech prób. Dziennik API zawiera też odpowiedzi dla równoległych kontaktów 532 i 533. Ostatni zatwierdzony kontakt to 530.

Czas 47 min 28 s. API podało zużycie o wartości 0,89046 USD. Dwie próby bez potwierdzonego użycia mają nadal łączną rezerwę 0,61460 USD. W 133 próbach zużycie wyjścia przekroczyło 1024 tokeny, maksimum wyniosło 2591.

[Wykres ukończonych rund](opinie.png) · [Porównanie](porownanie.json) · [Koszty i tokeny](koszt.json) · [Archiwum przebiegu i kodu](przebieg.tar.gz)

Archiwum zawiera dzienniki, scenariusz, prompty, konfigurację i dokładną wersję kodu wykonawczego (lokalny wariant argumentacyjny z równoległością z PR #22). Odtworzenie dziennika dało bajtowo identyczne pliki `snapshots.csv`, `updates.jsonl` i `trajectory.csv`.
