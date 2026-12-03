"""Build runnable scenarios from the survey profiles and the shared contact schedule."""

import argparse
import json
from pathlib import Path

from opinionlab import storage
from opinionlab.schemas import Scenario

PROFILE_SEEDS = {"sunday-trading": 316, "eu-integration": 323, "coal": 306, "conscription": 42, "cpk": 42}


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("definitions", nargs="*", type=Path, help="defaults to all five definitions")
    parser.add_argument("--out", type=Path, default=Path("runs/poland/scenarios"))
    args = parser.parse_args()
    template = storage.read_json(folder.parents[1] / "results/openai-1000/scenario.json", Scenario)
    args.out.mkdir(parents=True, exist_ok=True)

    for path in args.definitions or sorted(folder.glob("*.json")):
        definition = json.loads(path.read_text(encoding="utf-8"))
        scenario = Scenario.model_validate({
            **template.model_dump(), "agents": definition["agents"], "topic": definition["topic"],
            "initialization_type": "blind_survey",
            "seeds": {**template.seeds.model_dump(), "initialization": PROFILE_SEEDS[path.stem]},
        })
        scenario.scenario_id = storage.scenario_hash(scenario)
        destination = args.out / path.name
        storage.write_json_atomic(destination, scenario)
        print(destination)
