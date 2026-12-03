"""Rebuild the conscription and CPK panels using the sources listed in aggregate.md."""

import argparse
import csv
import json
import random
from bisect import bisect_right
from collections import Counter
from itertools import accumulate
from pathlib import Path

N_AGENTS = 20
SEED = 42
MIN_CELL = 5
N_DRAWS = 256

# GUS, 31 December 2021: urban men, urban women, rural men, rural women.
POPULATION = {
    "18–24": (703594, 693792, 610453, 566158),
    "25–34": (1510073, 1510393, 1034371, 952038),
    "35–44": (1918746, 1909058, 1251728, 1191113),
    "45–54": (1458219, 1516483, 1082979, 1030950),
    "55–64": (1308987, 1549307, 985316, 956163),
    "65+": (1827031, 2870957, 1042271, 1434883),
}
PARTIES = {
    "KW Prawo i Sprawiedliwość": "Prawo i Sprawiedliwość",
    "KKW Koalicja Obywatelska PO .N IPL Zieloni": "Koalicję Obywatelską",
    "KKW Trzecia Droga PSL-PL2050 Szymona Hołowni": "Trzecią Drogę",
    "KW Nowa Lewica": "Nową Lewicę",
    "KW Konfederacja Wolność i Niepodległość": "Konfederację",
    "KW Polska Jest Jedna": "inny komitet",
    "KW Bezpartyjni Samorządowcy": "inny komitet",
}


def election_profiles(path):
    weights = Counter()
    counts = Counter()
    with path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            vote = ""
            if row["Q10LH_A"] == "nie, nie głosowałem/am":
                vote = "Deklarujesz brak udziału w wyborach do Sejmu w 2023 r."
            elif row["Q10LH_A"] == "tak, głosowałem/am":
                party = PARTIES.get(row["Q10LH_B"])
                vote = (f"Deklarujesz głos na {party} w wyborach do Sejmu w 2023 r." if party else
                        "Deklarujesz udział w wyborach do Sejmu w 2023 r.")
            residence = "na wsi" if row["MSC"] == "wieś" else "w mieście"
            education = row["P66X"].replace("podstawowe, gimnazjalne", "podstawowe lub gimnazjalne")
            profile = (vote, row["P63X"].replace("-", "–"), row["P65"], residence, education)
            weights[profile] += float(row["waga"])
            for length in range(1, len(profile) + 1):
                counts[profile[:length]] += 1

    # Keep only details shared by at least five respondents in the original sample.
    sparse = {cell[:-1] for cell, count in counts.items() if count < MIN_CELL}
    grouped = Counter()
    for profile, weight in weights.items():
        for length in range(len(profile)):
            if profile[:length] in sparse:
                profile = profile[:length]
                break
        grouped[profile] += weight
    return sorted(grouped.items())


def write_panel(name, weighted_profiles):
    rng = random.Random(SEED)
    profiles, weights = zip(*weighted_profiles)
    cumulative = list(accumulate(weights))
    step = cumulative[-1] / N_AGENTS
    targets = Counter()
    for profile, weight in weighted_profiles:
        for field in enumerate(profile):
            targets[field] += weight / cumulative[-1]

    # From systematic draws, choose the panel closest to the source margins.
    best_error = float("inf")
    for _ in range(N_DRAWS):
        offset = rng.random()
        candidate = [profiles[bisect_right(cumulative, step * (i + offset))] for i in range(N_AGENTS)]
        counts = Counter(field for profile in candidate for field in enumerate(profile))
        error = sum((counts[field] / N_AGENTS - share) ** 2 for field, share in targets.items())
        if error < best_error:
            draw, best_error = candidate, error
    rng.shuffle(draw)

    agents = []
    for index, profile in enumerate(draw):
        vote, age, sex, residence, education = profile + ("",) * (5 - len(profile))
        person = sex.capitalize() or "Dorosła osoba"
        if age:
            person += " w wieku " + ("co najmniej 65 lat" if age == "65+" else f"{age} lat")
        facts = [person + "."]
        if residence:
            facts.append(f"Mieszkasz {residence}.")
        if education:
            facts.append(f"Masz wykształcenie {education}.")
        if vote:
            facts.append(vote)
        agents.append({"agent_id": index, "persona_id": f"{name}-{index + 1}", "persona_text": " ".join(facts)})

    path = Path(__file__).with_name(name + ".json")
    definition = json.loads(path.read_text(encoding="utf-8"))
    definition["agents"] = agents
    path.write_text(json.dumps(definition, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pgsw_tab", type=Path)
    args = parser.parse_args()
    cells = []
    for age, counts in POPULATION.items():
        for index, count in enumerate(counts):
            sex = ("mężczyzna", "kobieta")[index % 2]
            residence = "w mieście" if index < 2 else "na wsi"
            cells.append((("", age, sex, residence), count))
    write_panel("conscription", cells)
    write_panel("cpk", election_profiles(args.pgsw_tab))
