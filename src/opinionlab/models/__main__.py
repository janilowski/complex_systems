import json
import sys
from pathlib import Path
from uuid import uuid4

from opinionlab import schemas, storage

from .base import MODELS, prepare, snapshots

if __name__ == "__main__":
    source = Path(sys.argv[1])
    if source.is_dir():
        scenario = storage.read_json(source / "scenario.json", schemas.Scenario)
        models = {name: storage.read_json(source / name / "model.json", schemas.ModelConfig) for name in MODELS}
    else:
        scenario, models = prepare(json.loads(source.read_text()))
    output = Path(sys.argv[2])
    output.mkdir(parents=True)  # Keep earlier results intact.
    storage.write_json(output / "scenario.json", scenario)
    for name, model in models.items():
        directory = output / name
        directory.mkdir()
        storage.write_json(directory / "model.json", model)
        storage.write_csv(directory / "snapshots.csv", list(snapshots(model, scenario, uuid4().hex)), schemas.OpinionSnapshot)
