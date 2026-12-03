"""Reproduce the 20 blind profiles from one original RDS SPSS .tab file."""

import argparse
import csv
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path


N_AGENTS = 20
MIN_CELL = 5
N_DRAWS = 256
FIELDS = ("vote", "age", "sex", "town", "education", "work")
STUDIES = {
    "sunday-trading": {
        "wave": 316, "doi": "JXVFJF", "n": 981, "year": 2016,
        "fields": ("q131", "q164", "q165", "klm", "q15", "q10"),
        "statement": "Jest wrzesień 2016 r. W Polsce proponuje się ograniczyć handel w niedziele. "
                     "Otwarte mogłyby być m.in. sklepy obsługiwane przez właściciela, stacje benzynowe, "
                     "piekarnie, kioski i apteki. Zakaz nie obejmowałby wszystkich niedziel. "
                     "Czy popierasz wprowadzenie takiego zakazu?",
        "poles": ("poparcie dla proponowanego zakazu z wyjątkami", "sprzeciw wobec proponowanego zakazu"),
        "answers": {1: "Zdecydowanie popieram", 2: "Raczej popieram",
                    3: "Raczej jestem przeciwny(a)", 4: "Zdecydowanie jestem przeciwny(a)"},
    },
    "eu-integration": {
        "wave": 323, "doi": "QUWOGI", "n": 1075, "year": 2017,
        "fields": ("q69", "q169", "q170", "klm6", "q14", "q10"),
        "statement": "Jest przełom marca i kwietnia 2017 r. Jak oceniasz pogłębienie integracji wszystkich "
                     "państw UE? Rozważ także pozostawienie integracji na obecnym poziomie, wzmocnienie roli "
                     "państw narodowych, ściślejszą współpracę tylko części krajów lub wyjście Polski z UE.",
        "poles": ("poparcie dla pogłębienia integracji wszystkich państw UE",
                  "sprzeciw wobec pogłębienia integracji wszystkich państw UE"),
        "answers": {1: "Wyjście Polski z UE", 2: "Ograniczenie integracji i zwiększenie roli państw narodowych",
                    3: "Zachowanie obecnego stanu integracji", 4: "Pogłębienie integracji wszystkich państw członkowskich",
                    5: "Europa wielu prędkości"},
    },
    "coal": {
        "wave": 306, "doi": "MX7DHQ", "n": 951, "year": 2015,
        "fields": ("q82", "q44", "q45", "klm6", "q22", "q17"),
        "statement": "Jest listopad 2015 r. Czy w perspektywie najbliższych 20–30 lat Polska powinna "
                     "stopniowo odchodzić od energetyki opartej na węglu i rozwijać inne sposoby "
                     "wytwarzania energii, czy pozostać przede wszystkim przy krajowym węglu kamiennym?",
        "poles": ("stopniowe odejście od węgla na rzecz innych sposobów wytwarzania energii",
                  "oparcie energetyki przede wszystkim na krajowym węglu kamiennym"),
        "answers": {1: "Energetyka oparta przede wszystkim na krajowym węglu kamiennym",
                    2: "Stopniowe odchodzenie od energetyki opartej na węglu i rozwijanie innych sposobów produkcji energii"},
    },
}
PARTIES = {
    1: "Prawo i Sprawiedliwość", 2: "Platformę Obywatelską", 3: "Partię Razem", 4: "KORWiN",
    5: "Polskie Stronnictwo Ludowe", 6: "Zjednoczoną Lewicę", 7: "Kukiz’15",
    8: "Nowoczesną", 9: "inny komitet",
}


def recalled_vote(turnout, party):
    election = "w wyborach do Sejmu w 2015 r."
    if turnout == 2:
        return "Deklarujesz brak udziału w wyborach parlamentarnych w 2015 r."
    if turnout in (3, 9):
        return "W dniu wyborów parlamentarnych w 2015 r. nie przysługiwało Ci jeszcze prawo głosu ze względu na wiek."
    if turnout in (7, 8):
        return "Brak deklaracji o udziale w wyborach parlamentarnych w 2015 r."
    if turnout != 1:
        raise ValueError(f"Unknown turnout code {turnout}")
    if party in PARTIES:
        return f"Deklarujesz głos na {PARTIES[party]} {election}"
    if party == 10:
        return f"Deklarujesz oddanie nieważnego głosu {election}"
    if party == 97:
        return f"Deklarujesz udział {election}, ale nie pamiętasz wybranego komitetu."
    if party == 98:
        return f"Deklarujesz udział {election} i odmawiasz podania wybranego komitetu."
    raise ValueError(f"Unknown vote code {party}")


def read_survey(path, study):
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as file:
        for raw in csv.DictReader(file, delimiter="\t"):
            record = {key.lower(): value for key, value in raw.items()}
            if record["doi"] != "https://doi.org/10.18150/" + study["doi"]:
                raise ValueError("Wrong wave for this scenario")
            answer, turnout, party, town, education, work = (int(record[key]) for key in study["fields"])
            age = study["year"] - int(record["urodzony"])
            attributes = {
                "age": "18–34" if age < 35 else "35–54" if age < 55 else "55 lub więcej",
                "sex": {"1": "Mężczyzna", "2": "Kobieta"}[record["plec"]],
                "town": "na wsi" if town == 1 else "w mieście poniżej 100 tys. mieszkańców" if town < 5
                        else "w mieście liczącym co najmniej 100 tys. mieszkańców",
                "education": "co najwyżej gimnazjalne" if education < 4 else "zasadnicze zawodowe" if education == 4
                             else "średnie lub policealne" if education < 10 else "wyższe",
                "work": "Pracujesz zarobkowo." if work < 4 else "Obecnie nie pracujesz zarobkowo.",
                "vote": recalled_vote(turnout, party),
            }
            rows.append((answer, float(record["waga"]), attributes))
    if len(rows) != study["n"]:
        raise ValueError("Unexpected number of respondents")
    return rows


def shared_profiles(rows):
    # Split a cell only if every resulting profile occurs in at least five respondents.
    cells = [(list(range(len(rows))), {})]
    for field in FIELDS:
        next_cells = []
        for indices, profile in cells:
            groups = defaultdict(list)
            for i in indices:
                groups[rows[i][2][field]].append(i)
            if field == "vote":
                rare = [key for key, group in groups.items() if len(group) < MIN_CELL]
                if rare:
                    combined = [i for key in rare for i in groups.pop(key)]
                    # A small residual is merged with the smallest remaining party group.
                    if len(combined) < MIN_CELL:
                        combined.extend(groups.pop(min(groups, key=lambda group: len(groups[group]))))
                    groups[None] = combined
            if min(map(len, groups.values())) < MIN_CELL:
                next_cells.append((indices, profile))
            else:
                next_cells.extend((group, {**profile, field: value}) for value, group in groups.items())
        cells = next_cells
    result = {}
    for indices, profile in cells:
        for i in indices:
            result[i] = profile
    return result


def sample(rows, seed):
    by_answer = defaultdict(list)
    weights = Counter()
    targets = Counter()
    total = sum(weight for _, weight, _ in rows)
    for i, (answer, weight, attributes) in enumerate(rows):
        by_answer[answer].append(i)
        weights[answer] += weight
        for item in attributes.items():
            targets[item] += weight / total
    exact = {answer: N_AGENTS * weight / total for answer, weight in weights.items()}
    quotas = {answer: int(value) for answer, value in exact.items()}
    for answer in sorted(quotas, key=lambda a: exact[a] - quotas[a], reverse=True)[:N_AGENTS - sum(quotas.values())]:
        quotas[answer] += 1

    # Fix answer counts; choose the weighted draw closest to the survey's demographic and voting margins.
    rng = random.Random(seed)
    best_error = math.inf
    for _ in range(N_DRAWS):
        draw = []
        for answer, indices in by_answer.items():
            ranked = sorted(indices, key=lambda i: rng.expovariate(rows[i][1]))
            draw.extend(ranked[:quotas[answer]])
        counts = Counter(item for i in draw for item in rows[i][2].items())
        error = sum((counts[key] / N_AGENTS - prop) ** 2 for key, prop in targets.items())
        if error < best_error:
            best_draw, best_error = draw, error
    rng.shuffle(best_draw)
    return best_draw, weights


def persona(profile):
    facts = [profile.get("sex", "Dorosła osoba")]
    if "age" in profile:
        age = profile["age"]
        facts[0] += " w wieku " + (f"{age} lat" if age != "55 lub więcej" else "co najmniej 55 lat")
    facts[0] += "."
    if "town" in profile:
        facts.append(f"Mieszkasz {profile['town']}.")
    if "education" in profile:
        facts.append(f"Masz wykształcenie {profile['education']}.")
    if "work" in profile:
        facts.append(profile["work"])
    if profile.get("vote"):
        facts.append(profile["vote"])
    return " ".join(facts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=STUDIES)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    study = STUDIES[args.name]
    rows = read_survey(args.data, study)
    profiles = shared_profiles(rows)
    draw, weights = sample(rows, study["wave"])
    answers = {**study["answers"], 7: "Trudno powiedzieć", 8: "Odmowa odpowiedzi"}
    topic = {"topic_id": args.name, "statement": study["statement"], "language": "pl",
             "topic_type": "normative", "positive_pole": study["poles"][0], "negative_pole": study["poles"][1],
             "framing_id": f"cbos-{study['wave']}"}
    agents = [{"agent_id": j, "persona_id": f"{args.name}-{j + 1}", "persona_text": persona(profiles[i]),
               "survey_answer": answers[rows[i][0]]} for j, i in enumerate(draw)]
    output = Path(__file__).with_name(args.name + ".json")
    output.write_text(json.dumps({"topic": topic, "agents": agents}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for code, weight in sorted(weights.items()):
        print(answers[code], f"{100 * weight / sum(weights.values()):.1f}%", sum(rows[i][0] == code for i in draw), sep="\t")


if __name__ == "__main__":
    main()
