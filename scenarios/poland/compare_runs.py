"""Compare committed contacts from two blind runs of the same Sunday-trading scenario."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from opinionlab.llm.agent import normalized_sentences
from readout import SURVEY, direction


def describe(events, messages, initial):
    current = initial.copy()
    own_sentences = defaultdict(set)
    texts = defaultdict(list)
    repeats = Counter()
    movement = Counter()
    changed_agents = set()
    changes = direction_changes = opposing = 0

    for event in events:
        speaker, listener = event["source"], event["target"]
        before, other = current[listener], current[speaker]
        if (before, other) != (event["target_pre_norm"], event["source_pre_norm"]):
            raise ValueError(f"History differs before contact {event['event_id']}")
        utterance, reaction = messages[event["message_id"]], messages[event["response_id"]]
        for message in (utterance, reaction):
            role, text = message["message_type"], message["text"]
            texts[role].append(text)
            # Compare whole sentences with anything this agent said earlier in either role.
            previous = own_sentences[message["agent_id"]]
            sentences = normalized_sentences(text)
            repeats[role] += bool(previous.intersection(sentences)) or len(set(sentences)) < len(sentences)
            previous.update(sentences)

        after = reaction["opinion"]["score"]
        opposing += before is not None and other is not None and before * other < 0
        if after == before:
            continue
        changes += 1
        direction_changes += direction(after) != direction(before)
        changed_agents.add(listener)
        current[listener] = after
        if None in (other, before, after):
            movement["not_scored"] += 1
            continue
        # Compare distances in integer hundredths, including changes that cross the speaker.
        old, new, partner = (round(100 * x) for x in (before, after, other))
        delta = abs(new - partner) - abs(old - partner)
        movement["toward" if delta < 0 else "away" if delta > 0 else "equidistant"] += 1

    return {
        "contacts": len(events), "opposing_contacts": opposing,
        "score_changes": changes, "direction_changes": direction_changes, "changed_agents": len(changed_agents),
        "movement_on_changed_contacts": movement,
        "ending_directions": Counter(map(direction, current.values())),
        "speech": {role: {
            "unique_whole_messages": len(set(lines)), "median_words": median(len(s.split()) for s in lines),
            "messages_repeating_own_sentence": repeats[role],
        } for role, lines in texts.items()},
    }


def compare(baseline, experiment):
    runs = []
    for path in (baseline, experiment):
        manifest = json.loads((path / "manifest.json").read_text())
        scenario = json.loads((path / "scenario.json").read_text())
        if (scenario["topic"]["topic_id"] != "sunday-trading" or scenario["scenario_id"] != manifest["scenario_id"]
                or not manifest["model"]["parameters"].get("blind_start")):
            raise ValueError("Expected a blind Sunday-trading run")
        survey = {a["agent_id"]: SURVEY[a["survey_answer"]] for a in scenario["agents"]}
        messages = {m["message_id"]: m for m in map(json.loads, (path / "messages.jsonl").read_text().splitlines())}
        initial = {m["agent_id"]: m["opinion"]["score"] for m in messages.values() if m["message_type"] == "initial"}
        if initial.keys() != survey.keys():
            raise ValueError("Incomplete initial survey")
        events = list(map(json.loads, (path / "events.jsonl").read_text().splitlines()))
        runs.append((manifest, initial, events, messages, survey))

    (old_manifest, old_scores, old_events, _, _), (new_manifest, new_scores, new_events, _, _) = runs
    if old_manifest["scenario_id"] != new_manifest["scenario_id"]:
        raise ValueError("Scenarios differ")
    shared = min(100, len(old_events), len(new_events))
    for a, b in zip(old_events[:shared], new_events[:shared], strict=True):
        if any(a[k] != b[k] for k in ("event_id", "source", "target")):
            raise ValueError("Contact schedules differ")

    pairs = [(score, new_scores[i]) for i, score in old_scores.items()]
    result = {
        "shared_contacts": shared,
        "agents_with_different_initial_score": sum(a != b for a, b in pairs),
        "agents_with_different_initial_direction": sum(direction(a) != direction(b) for a, b in pairs),
    }
    for name, (manifest, initial, events, messages, survey) in zip(("baseline", "experiment"), runs, strict=True):
        result[name] = {
            "run_id": manifest["run_id"], "status": manifest["status"],
            "initial_directions": Counter(map(direction, initial.values())),
            "initial_survey_matches": sum(direction(score) == survey[i] for i, score in initial.items()),
            "shared": describe(events[:shared], messages, initial),
            "all_committed": describe(events, messages, initial),
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("experiment", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.baseline, args.experiment), indent=2))
