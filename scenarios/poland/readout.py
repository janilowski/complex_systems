"""Compare the Sunday-trading survey with the model's blind start and final opinions."""

import argparse
import json
from collections import Counter
from pathlib import Path

from opinionlab import schemas, storage


SURVEY = {
    "Zdecydowanie popieram": "support", "Raczej popieram": "support",
    "Raczej jestem przeciwny(a)": "oppose", "Zdecydowanie jestem przeciwny(a)": "oppose",
    "Trudno powiedzieć": "undecided",
}
DIRECTIONS = ("support", "oppose", "neutral", "undecided")


def direction(score):
    if score is None:
        return "undecided"
    if score == 0:
        return "neutral"
    return "support" if score > 0 else "oppose"


def readout(directory):
    scenario = storage.read_json(directory / "scenario.json", schemas.Scenario)
    manifest = storage.read_json(directory / "manifest.json", schemas.RunManifest)
    if (manifest.status != "completed" or not manifest.model.parameters.get("blind_start")
            or scenario.topic.topic_id != "sunday-trading"):
        raise ValueError("Expected a completed blind Sunday-trading run")

    rows = storage.read_csv(directory / "snapshots.csv", schemas.OpinionSnapshot)
    schemas.validate_snapshots(rows, scenario, manifest)
    last = manifest.observed_sweeps(scenario)
    initial = {r.agent_id: r.opinion_norm for r in rows if r.sweep == 0}
    final = {r.agent_id: r.opinion_norm for r in rows if r.sweep == last}
    human = {a.agent_id: SURVEY[a.survey_answer] for a in scenario.agents}
    pairs = Counter((human[i], direction(initial[i])) for i in human)

    # Count every change, including moves reversed before the next snapshot.
    updates = storage.read_jsonl(directory / "updates.jsonl", schemas.AgentUpdate)
    if len(updates) != last * scenario.exposures_per_sweep or any(
        u.run_id != manifest.run_id or u.scenario_id != scenario.scenario_id for u in updates
    ):
        raise ValueError("Updates do not match the completed run")
    moves = [u for u in updates if u.pre_norm != u.post_norm]

    return {
        "run_id": manifest.run_id, "agents": len(human),
        "committed_contacts": len(updates), "scheduled_contacts": len(scenario.schedule),
        "survey": Counter(human.values()), "initial": Counter(map(direction, initial.values())),
        "final": Counter(map(direction, final.values())),
        "confusion_human_rows_model_columns": {
            row: {col: pairs[row, col] for col in DIRECTIONS} for row in DIRECTIONS
        },
        "initial_matches": sum(pairs[d, d] for d in DIRECTIONS),
        "majority_baseline_matches": max(Counter(human.values()).values()),
        "score_changes": len(moves),
        "direction_changes": sum(direction(u.pre_norm) != direction(u.post_norm) for u in moves),
        "changed_agents": len({u.agent_id for u in moves}),
        "net_changed_agents": sum(initial[i] != final[i] for i in human),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    print(json.dumps(readout(parser.parse_args().run), indent=2))
