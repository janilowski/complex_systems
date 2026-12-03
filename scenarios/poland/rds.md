# Trzy scenariusze z mikrodanych CBOS

Źródłem są trzy badania Fundacji Centrum Badania Opinii Społecznej z serii
„Aktualne problemy i wydarzenia”, udostępnione przez Polskie Archiwum Danych
Społecznych w Repozytorium Danych Społecznych. Adaptacje obejmują sformułowanie
tezy, dobór profili, uogólnienie ich cech i skróty nazw odpowiedzi. Trzy
definicje JSON oparte na tych zbiorach udostępniamy na tej samej licencji
co pliki źródłowe. [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.pl)

| Badanie | Próba | Odpowiedź | Udział i głos do Sejmu w 2015 r. | Źródła |
|---|---:|---|---|---|
| Handel w niedziele, 8–15 IX 2016 | 981 | q131 | q164, q165 | [Zbiór 316](https://doi.org/10.18150/JXVFJF) · [Dane](https://rds.icm.edu.pl/api/access/datafile/493) · [Kwestionariusz i słownik](https://rds.icm.edu.pl/api/access/datafile/1170) |
| Integracja UE, 30 III–6 IV 2017 | 1075 | q69 | q169, q170 | [Zbiór 323](https://doi.org/10.18150/QUWOGI) · [Dane](https://rds.icm.edu.pl/api/access/datafile/2167) · [Kwestionariusz i słownik](https://rds.icm.edu.pl/api/access/datafile/2285) |
| Energetyka węglowa, 5–11 XI 2015 | 951 | q82 | q44, q45 | [Zbiór 306](https://doi.org/10.18150/MX7DHQ) · [Dane](https://rds.icm.edu.pl/api/access/datafile/1751) · [Kwestionariusz i słownik](https://rds.icm.edu.pl/api/access/datafile/1750) |

Płeć i klasę miejscowości odczytano z próby, a przedział wieku z różnicy
między rokiem badania i rokiem urodzenia. Wykształcenie pochodzi odpowiednio
z q15, q14 i q22, praca zarobkowa z q10, q10 i q17. Głos oznacza własną
deklarację respondenta o przeszłych wyborach. Profil przechowuje tylko opis
wspólny dla przynajmniej pięciu osób z danej fali. Skrypt pomija cechę,
gdy podział grupy ujawniłby mniejszą komórkę. Dlatego liczba informacji
w opisach jest różna. Oryginalna kategoria odpowiedzi pozostaje osobno
w `survey_answer`.

Liczebności odpowiedzi dla 20 agentów podzielono metodą największych reszt
według wag poststratyfikacyjnych `WAGA`. W obrębie odpowiedzi losowano
bez zwracania, z prawdopodobieństwem kolejnego wyboru proporcjonalnym do
wagi. Spośród 256 losowań wybrano zestaw o najmniejszej sumie kwadratów
odchyleń od ważonych udziałów kategorii wieku, płci, miejsca zamieszkania,
wykształcenia, pracy i głosu. Te cechy oraz odpowiedź pochodzą z jednego
wiersza. Na końcu kolejność agentów przetasowano. Ziarnem jest numer fali.

| Scenariusz | Kolejność odpowiedzi | Ważony udział w badaniu | Liczba agentów z daną odpowiedzią |
|---|---|---|---|
| Handel | zdecydowanie za / raczej za / raczej przeciw / zdecydowanie przeciw / trudno powiedzieć | 33,6% / 27,4% / 17,5% / 14,9% / 6,6% | 7 / 5 / 4 / 3 / 1 |
| UE | wyjście / ograniczenie integracji / status quo / pogłębienie dla wszystkich / wiele prędkości / trudno powiedzieć / odmowa | 3,1% / 13,4% / 31,5% / 41,2% / 3,7% / 6,7% / 0,4% | 1 / 3 / 6 / 8 / 1 / 1 / 0 |
| Węgiel | pozostać przy węglu / stopniowo odchodzić / trudno powiedzieć | 29,7% / 61,6% / 8,7% | 6 / 12 / 2 |

Panele odtwarzają podziały w latach badań. Przy 20 profilach jedna osoba
odpowiada pięciu punktom procentowym. Największa różnica wśród uwzględnionych
kategorii demograficznych i wyborczych przed uogólnieniem profili wyniosła
odpowiednio 11,8, 7,3 i 7,9 pkt proc. CBOS pytał o preferowaną wizję UE;
model ocenia pogłębienie integracji wszystkich krajów. Zwłaszcza odpowiedź
„Europa wielu prędkości” nie ma jednoznacznego odpowiednika liczbowego.
Pytanie o węgiel dotyczy perspektywy 20–30 lat, a ludzka odpowiedź
wyznacza kierunek bez pomiaru siły.

## Odtworzenie

Pobierz plik danych jednej z fal z tabeli i podaj go skryptowi, np.

```sh
python3 scenarios/poland/sample_rds.py sunday-trading /tmp/CBOS_201622_316_SPSS.tab
```

Warianty `eu-integration` i `coal` działają analogicznie. Skrypt zapisuje
definicję obok siebie i wypisuje porównanie liczebności. Źródłowe pliki
jednostkowe pozostają poza repozytorium.
