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

### Analiza zapisanego przebiegu (#4)

```sh
uv run python -m opinionlab.analysis runs/example/hk hk-metrics.csv > hk-summary.json
```

Pierwszy argument to katalog modelu klasycznego lub przebiegu LLM zawierający
`snapshots.csv`. CSV podaje miary po każdej rundzie, łącznie z rundą 0. JSON
podaje końcowy wzorzec i stabilność. Wartość `null` w polu `stable` oznacza
mniej niż pięć przejść. Puste pole wartości w CSV oznacza miarę nieokreśloną.

Wersja `opinion-v1` liczy średnią i wariancję populacyjną na skali znormalizowanej.
Udziały pięciu kategorii opisują cały rozkład. Każda kategoria z udziałem co
najmniej 10% stanowi jedną istotną grupę. `dominant_gap` mierzy odległość
dwóch najliczniejszych istotnych kategorii. Wynik jest pusty, gdy grup jest
mniej niż dwie lub remis uniemożliwia jednoznaczny wybór pary. `camp_gap`
mierzy odległość średnich przeciwnych obozów. Bez jednego z obozów wynosi zero.

`bimodal` wynosi 1 dla dokładnie dwóch szczytów histogramu o wysokości co
najmniej 10%, rozdzielonych niższym słupkiem. Sąsiednie słupki o tej samej
wysokości tworzą jedno plateau. Szczyt może wypaść na krańcu skali. To opis
pięciu kategorii, a klasyfikację polaryzacji wyznaczają osobno kryteria z tabeli.
Stabilny rozkład jednostajny spełnia kryterium fragmentacji i ma `bimodal=0`.
W analizie wrażliwości próg istotnej grupy i maksymalny udział neutralnych
zmieniamy kolejno z 10% na 5% i 15%, za każdym razem zmieniając jeden próg.
Dla wcześniej wykonanych pilotaży to sprawdzenie retrospektywne.

`neighbor_correlation` to korelacja Pearsona opinii agenta ze średnią opinią
jego sąsiadów w tej samej rundzie. Pomijamy izolowanych agentów. Mniej niż
dwóch agentów z sąsiadami lub stałe wartości którejkolwiek zmiennej dają
puste pole. Dla natywnego Baumanna sąsiadami są różni nadawcy odnotowani dla
odbiorcy w danej rundzie. Bez dziennika kontaktów korelacja pozostaje pusta.

## 8. Plan analizy

Zaczynamy od prób technicznych na ER, WS i SBM oraz sprawdzenia zapisu i odtwarzania danych. Następnie wykonujemy modele klasyczne, z co najmniej 30 powtórzeniami na warunek.

Pilotaż LLM obejmuje jeden temat, rozkład balanced, trzy topologie i po trzy scenariusze na topologię. Temperaturę i pamięć utrzymujemy stałe. Po pomiarze kosztu rozszerzamy eksperyment o kolejne temperatury, persony, rozkłady i tematy.

Wyniki pokazujemy jako trajektorie agentów, przebieg średniej i polaryzacji, histogramy końcowe oraz diagramy fazowe. Na diagramach podajemy udział poprawnych przebiegów kończących się danym stanem.

Modele porównujemy parami na wspólnych scenariuszach. Raportujemy średnie i 95-procentowe przedziały ufności, uwzględniając grupowanie powtórzeń według scenariusza.

Dodatkowo dopasowujemy próg ufności i współczynnik kompromisu Deffuanta do trajektorii LLM. Dopasowanie i ocenę wykonujemy na osobnych scenariuszach. Podobna trajektoria nie oznacza, że oba modele mają ten sam mechanizm.

## Lokalny pilotaż agentów LLM

LangChain wywołuje lokalny model Qwen przez llama.cpp. Każdy agent zna swoją personę,
początkową i obecną opinię oraz historię własnych rozmów. W pilotażu porównawczym
zachowujemy kolejność par z modelu klasycznego. Dla każdej pary losujemy, kto mówi,
a kto odpowiada, i zapisujemy role w harmonogramie wspólnym dla obu temperatur.

Mówiący wyraża swoją obecną opinię. Odbiorca czyta tę wypowiedź i podaje własną opinię
po jej przeczytaniu. Dopiero po zatwierdzeniu obu wypowiedzi rozmowa trafia do pamięci
uczestników, a opinia odbiorcy staje się widoczna w następnym kontakcie.
Po wyczerpaniu prób przebieg kończy się błędem. Trajektorie można odtworzyć z dziennika
zatwierdzonych zdarzeń i wypowiedzi.

Kierunek i siłę stanowiska podaje sam model. Ręczna ocena próbki sprawdza, czy tekst
uzasadnia deklarowaną opinię. Szczegóły pomiaru i komendy odtworzenia zawiera [README](../README.md).
