# Cztery polskie sondaże. Luna, 3 grudnia 2026

W każdym badaniu 20 agentów podaje niezależną ocenę przed pierwszą rozmową. Następnie agent słucha argumentów i ocenia tezę ponownie na skali od −1 do +1, z krokiem 0,01 i możliwością braku zdania. Wszystkie badania wykorzystują prompty argumentacyjne z badania o handlu w niedziele, identyczną sieć i do 1000 kontaktów. Luna działa w taryfie Standard, z rozumowaniem medium, z limitem 102 400 tokenów wyjścia i maksymalnie sześcioma równoległymi rozmowami na scenariusz. Próg wczesnego zatrzymania wynosi 100 kontaktów. [Metoda i źródła paneli](../../scenarios/poland/README.md)

Kolumny „za” podają liczbę agentów z oceną dodatnią. Przejście oznacza bezpośrednią zmianę znaku oceny słuchacza. Koszt obejmuje wywołania, dla których API zwróciło użycie.

| Scenariusz | Rozmowy | Za na początku / na końcu | Zmiany oceny | Przejścia | Koszt USD | Zakończenie |
|---|---:|---:|---:|---:|---:|---|
| [Odejście od węgla](odejscie-od-wegla/summary.json) | 65 | 14 / 14 | 34 | 0 | 0.0398 | Dwie oceny poza krokiem 0,01, potem przekroczenie czasu oczekiwania |
| [Pogłębienie integracji UE](integracja-unii-europejskiej/summary.json) | 67 | 9 / 9 | 35 | 0 | 0.0417 | Trzy oceny poza krokiem 0,01 |
| [Powszechny pobór w czasie pokoju](powszechny-pobor-w-czasie-pokoju/summary.json) | 320 | 0 / 0 | 21 | 0 | 0.3865 | stabilizacja |
| [Budowa CPK](centralny-port-komunikacyjny/summary.json) | 1000 | 20 / 20 | 187 | 0 | 2.6164 | 1000 rozmów |

Każdy podkatalog zawiera archiwum surowych prób, rozmów, konfiguracji i kodu oraz koszt poszczególnych prób. Odtworzone trajektorie, aktualizacje i przekroje rund sprawdzono bajt po bajcie. Liczebności opisują symulację 20 person na temat. W panelach CPK i poboru dostępne są tylko zbiorcze wyniki sondażu.

Na porównywalnym odcinku pierwszych 65 rozmów siła stanowiska zmieniła się 34 razy przy węglu, 34 przy UE, 14 przy poborze i 23 przy CPK. W panelu poboru już przed rozmowami wszystkie persony opowiedziały się przeciw, a w panelu CPK wszystkie za. Sondaże źródłowe odnotowały odpowiednio 54% i 61,1% poparcia. [Wyniki CBOS i IBRiS oraz sposób budowy paneli](../../scenarios/poland/aggregate.md)

Potwierdzone zużycie czterech przebiegów wyniosło 3,084443970 USD. Po pięciu wywołaniach API nie zwróciło użycia. Rejestr zarezerwował na te wywołania 1,5365 USD. Po zakończeniu serii w całym budżecie Luny pozostało 8,2430 USD dostępnych z 16 USD. [Zmiana limitu](budzet.json)

[start.py](start.py) zapisuje sposób uruchomienia tej serii z historycznym wykonawcą, wspólnym rejestrem i początkowym limitem budżetu. Kod wykonawcy znajduje się w katalogu `runner/src` każdego archiwum.
