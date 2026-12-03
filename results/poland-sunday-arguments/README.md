# Handel w niedziele. Rozmowa przez argumenty

Powtarzamy [pilotaż Luny](../poland-sunday/README.md) na scenariuszu CBOS z września 2016 r.
Zmieniamy instrukcje [nadawcy](../../prompts/arguments/speaker.txt) i [słuchacza](../../prompts/arguments/listener.txt).
Nadawca uzasadnia konkretną konsekwencję, a słuchacz ocenia ją w świetle swojej sytuacji.
Liczbowa ocena pozostaje prywatna. Obie strony mogą odwoływać się do swoich wcześniejszych racji.
Opcja `--unique-sentences` sprawdza zdania publiczne we wszystkich rozmowach danego agenta,
w obu rolach. Model może wrócić do tej samej myśli innymi słowami.

Ponowny ślepy start, sieć, kolejność kontaktów, próg stabilności 100 i wysiłek
rozumowania `medium` odpowiadają poprzedniemu przebiegowi. Ślepy start to nowy
pomiar 20 tych samych profili. Porównujemy zmiany ocen, ich kierunek względem
rozmówcy i powtórzenia na pierwszych 100 wspólnych kontaktach oraz wynik końcowy.
Przebieg badawczy używa taryfy Standard. W dwóch próbach startu Flex API zwróciło
sześć bezpłatnych odmów 429 i jedną płatną odpowiedź kontrolną (0,0000256 USD).
W obu próbach liczba odpowiedzi ankietowych i kontaktów wyniosła zero.

## Pierwsze 100 kontaktów w obu przebiegach

| Miara | Pierwotne instrukcje | Argumenty i kontrola powtórzeń |
|---|---:|---:|
| Zmiany oceny słuchacza | 0 | 52 |
| Agenci, którzy zmienili ocenę | 0 | 17 |
| Zmiany ku ocenie rozmówcy / od jego oceny | 0 / 0 | 46 / 6 |
| Zmiany kierunku stanowiska | 0 | 0 |
| Publiczne wiadomości powtarzające wcześniejsze zdanie agenta | 91/200 | 0/200 |
| Różne wypowiedzi nadawcy | 28/100 | 100/100 |

W obu pomiarach początkowych 13 agentów poparło zakaz, a 7 było przeciw.
W nowej próbie wynik dla konkretnej persony był zgodny z kierunkiem
odpowiedzi CBOS w 11/20 przypadków, w poprzedniej w 9/20.
U 15 osób początkowa ocena liczbowa różniła się między przebiegami, u dwóch różnił
się jej znak. Każdy wariant rozegrano raz. Zmieniliśmy obie instrukcje i wprowadziliśmy
kontrolę powtórzeń, więc nie przypisujemy efektu pojedynczej zmianie.

## 262 zatwierdzone rozmowy

W 97 rozmowach zmieniła się siła stanowiska słuchacza. Dotyczyło to 18 osób.
83 zmiany zbliżyły słuchacza do oceny nadawcy, a 14 go oddaliło. Nikt nie zmienił
strony. Wśród 524 publicznych wypowiedzi nie wykryto dosłownego powtórzenia
własnego zdania. Kontrola dopuszcza parafrazy i powracanie do tych samych racji.

W kontakcie 263 nadawca trzy razy wykorzystał limit 1024 tokenów wyjścia,
obejmujący rozumowanie, i nie zwrócił kompletnej odpowiedzi. Eksport kończy się
na kontakcie 262. Warunek 100 kontaktów bez zmiany nie został osiągnięty.
Łącznie 574 wywołania Standard zajęły 38 min 2 s i kosztowały 0,29271504 USD.
Odtworzenie dziennika dało bajtowo identyczne oceny, aktualizacje i trajektorie.

[Wykres](opinie.png) · [Porównanie](comparison.json) · [Archiwum](luna-standard.tar.gz)

[Dzienniki dwóch prób startu Flex bez zatwierdzonych rozmów](proby-startu-flex.tar.gz)

## Uruchomienie

```sh
uv run --locked --group llm --env-file .env python -m opinionlab.llm openai \
  runs/poland/scenarios/sunday-trading.json --prompts prompts/arguments \
  --model gpt-6-luna --reasoning-effort medium \
  --blind-start --unique-sentences --stop-after-unchanged 100 \
  --runs runs/openai-1000/luna --budget-usd 10 --budget-ledger runs/openai-1000/luna/budget.sqlite
```
