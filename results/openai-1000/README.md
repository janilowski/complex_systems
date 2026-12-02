# Luna i Sol na wspólnym scenariuszu

Porównujemy po jednej trajektorii `gpt-6-luna` i `gpt-6.2-sol` dla tezy
o pracy zdalnej. Zachowujemy 20 agentów, ich persony, początkowe opinie,
63 krawędzie oraz pierwsze 200 kontaktów z lokalnego pilotażu Qwena.
Harmonogram wydłużamy do 50 rund po 20 kontaktów. Oba modele dostają
ten sam [scenariusz](scenario.json) i pełną historię rozmów danego agenta.

Każdy przebieg obejmuje dwa wywołania kontrolne oraz po dwie odpowiedzi
na kontakt. Ustawiamy niski wysiłek rozumowania i limit 1024 tokenów
wyjścia na odpowiedź. Limit wydatków wynosi 10 USD dla Luny i 30 USD
dla Sol, łącznie z próbami kontrolnymi i ponowieniami.

Miarą końcową jest klasyfikacja `opinion-v1` ze stabilnością i analizą
wrażliwości progów. Dwie trajektorie opisują ten jeden scenariusz.
