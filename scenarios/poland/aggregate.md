# Pobór i CPK

W tych dwóch panelach można porównać rozkład początkowych stanowisk modelu z rozkładem odpowiedzi w sondażu. Żaden profil nie zawiera indywidualnej odpowiedzi na pytanie o pobór lub CPK.

| Sondaż | Zdecydowanie za¹ | Raczej za | Raczej przeciw | Zdecydowanie przeciw | Brak zdania² |
|---|---:|---:|---:|---:|---:|
| Pobór, CBOS 2022 | 25% | 29% | 24% | 15% | 7% |
| CPK, IBRiS 2024 | 29,2% | 31,9% | 15,0% | 6,4% | 17,5% |

¹ W CBOS pierwsza odpowiedź mówiła o konieczności przywrócenia poboru.
² CBOS połączył „trudno powiedzieć” i odmowę odpowiedzi. IBRiS podaje grupę „nie wiem / trudno powiedzieć”. Na skali modelu osobno dostępne są brak stanowiska i środek skali.

## Pobór w czasie pokoju

CBOS pytał 1084 dorosłych między 27 czerwca a 7 lipca 2022 r. o przywrócenie powszechnego poboru w czasie pokoju. Aneks podaje rozkłady m.in. dla płci, wieku, wielkości miejscowości i wykształcenia. Wśród kobiet i mężczyzn poparcie wynosiło po 54%, a zdecydowany sprzeciw odpowiednio 13% i 18%. Tabela partyjna dotyczy zamiaru głosowania w hipotetycznych wyborach. [CBOS, komunikat 103/2022, rys. 1, tab. 1 i aneks](https://www.cbos.pl/SPISKOM.POL/2022/K_103_22.PDF)

Podstawą 20 syntetycznych profili jest 30 915 063 dorosłych mieszkańców Polski według GUS na 31 grudnia 2021 r. Zsumowaliśmy roczniki od 18 lat w sześciu przedziałach wieku CBOS, osobno dla obu płci oraz dla wsi i miast. W ten sposób powstały 24 grupy o znanych liczebnościach. Agent otrzymuje wyłącznie cechy takiej grupy. [GUS, Rocznik Demograficzny 2022, tab. 15, s. 140–142](https://stat.gov.pl/files/gfx/portalinformacyjny/en/defaultaktualnosci/3328/3/16/1/demographic_yearbook_of_poland_2022.pdf#page=142)

## Budowa CPK

IBRiS zapytał telefonicznie 1000 osób 7–8 maja 2024 r. o samą budowę CPK. Polsat opublikował także poparcie i sprzeciw wśród osób deklarujących głos na dany komitet w wyborach do Sejmu w 2023 r. [IBRiS dla Wydarzeń Polsatu, 9 maja 2024](https://www.polsatnews.pl/wiadomosc/2024-05-09/czy-cpk-powinno-powstac-polacy-maja-jasne-zdanie/)

| Deklarowany głos w 2023 r. | Za budową | Przeciw budowie |
|---|---:|---:|
| PiS | 88% | 10% |
| KO | 45% | 34% |
| Trzecia Droga | 65% | 23% |
| Lewica | 30% | 44% |
| Konfederacja | 70% | 27% |

Profile pochodzą z odrębnego badania PGSW 2023 (1500 wywiadów). Deklaracja wyborcza i cechy demograficzne każdego profilu wystąpiły razem w tych danych. Zmienne to udział w wyborach i głos do Sejmu (`Q10LH_A`, `Q10LH_B`), grupa wieku (`P63X`), płeć (`P65`), miasto lub wieś (`MSC`) i wykształcenie (`P66X`). Wykorzystaliśmy wagę `waga`. Szczegóły profilu są ujawniane w tej kolejności, dopóki każda powstała podgrupa liczy co najmniej pięć wywiadów. Trzy osoby w panelu deklarują absencję, jedna podaje tylko udział, szesnaście wskazuje komitet. Wyniki IBRiS służą wyłącznie do porównań grupowych. [Cześnik i in., PGSW 2023, Harvard Dataverse, V1](https://doi.org/10.7910/DVN/KETAJF) · [Książka kodowa](https://dataverse.harvard.edu/api/access/datafile/11583450)

## Odtworzenie paneli

Skrypt wykonuje dla każdego panelu 256 losowań systematycznych z prawdopodobieństwem proporcjonalnym do liczebności GUS lub sumy wag PGSW i ziarnem 42. Wybiera zestaw 20 profili o najmniejszej sumie kwadratów odchyleń od udziałów poszczególnych cech w źródle, a następnie losuje ich kolejność. Przy 20 osobach jeden agent zmienia wynik o 5 punktów procentowych.

```sh
curl -fL 'https://dataverse.harvard.edu/api/access/datafile/11583443' -o /tmp/pgsw-2023.tab
python3 scenarios/poland/sample_aggregate.py /tmp/pgsw-2023.tab
```
