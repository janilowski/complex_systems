title: Uruchomić agentów LLM z personą i pamięcią
state: OPEN
author: janilowski
labels: enhancement, P1
comments: 0
assignees:
projects:
milestone:
number: 5
--
Zbudować lokalną symulację przez Ollama; zacząć od modelu 7–8B, jeśli pozwala sprzęt.
Wybrany model na początek: `qwen3.5:9b`

- [ ] Zapisać model i jego identyfikator, kwantyzację, wersję Ollama, parametry próbkowania oraz limity czasu, kontekstu i tokenów.
- [ ] Każdy agent ma personę, początkową opinię i pamięć. W rundzie czyta wypowiedzi sąsiadów według zapisanego harmonogramu; kolejność i moment aktualizacji są jawne.
- [ ] Zapisywać tekst oraz stanowisko na ustalonej skali. Walidować odpowiedzi, rejestrować błędy i ponowienia bez dopisywania brakujących opinii.
- [ ] Ręcznie sprawdzić zgodność próbki tekstów z oceną liczbową. Porównać samoocenę z niezależnym odczytem opinii przed wyborem metody pomiaru.
- [ ] Wykonać mały przebieg z kontrolowaną temperaturą i ziarnami, rejestrując koszt.

Ukończenie: zapisany scenariusz daje pełne trajektorie i wypowiedzi; README pozwala uruchomić go na drugim komputerze.

Źródła: [Ollama Chat](https://docs.ollama.com/api/chat), [parametry](https://docs.ollama.com/modelfile), [Chuang, §I: pomiar opinii](https://aclanthology.org/2024.findings-naacl.211.pdf).
