import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import numpy as np

from opinionlab import schemas, storage

from .base import MODELS, prepare, snapshots


def _run(directory, model, scenario, git_commit, execution_id):
    directory.mkdir()
    manifest = schemas.RunManifest(
        schema_version=scenario.schema_version, run_id=uuid4().hex, scenario_id=scenario.scenario_id,
        model=model, repetition_id=0, execution_id=execution_id, status="running",
        started_at=datetime.now(UTC).isoformat(), git_commit=git_commit, python_version=platform.python_version(),
        package_versions={name: version(name) for name in ("numpy", "networkx", "pydantic")},
        scenario_hash=scenario.scenario_id, model_config_hash=storage.content_hash(model.model_dump(mode="json")),
        prompt_hashes={},
    )
    path = directory / "manifest.json"
    events = directory / "events.jsonl"
    storage.create_immutable_json(path, manifest)

    def record_contact(event_id, sweep, source, target, opinions, compatible):
        raw = opinions[[source, target]]
        norm = (np.searchsorted(schemas.OPINION_THRESHOLDS, raw, side="right") - 2) / 2
        storage.append_jsonl(events, schemas.InteractionResult(
            run_id=manifest.run_id, scenario_id=scenario.scenario_id, event_id=event_id, sweep=sweep,
            source=source, target=target, source_pre_raw=raw[0], target_pre_raw=raw[1],
            source_pre_norm=norm[0], target_pre_norm=norm[1], confidence_compatible=compatible,
            exposure_delivered=True, status="ok",
        ))

    try:
        storage.write_json(directory / "model.json", model)
        storage.write_jsonl(events, [])
        rows = list(snapshots(model, scenario, manifest.run_id, record_contact))
        storage.write_csv(directory / "snapshots.csv", rows, schemas.OpinionSnapshot)
        manifest.status = "completed"
        manifest.finished_at = datetime.now(UTC).isoformat()
        storage.update_manifest(path, manifest, scenario)
    except (Exception, KeyboardInterrupt) as error:
        manifest.status = "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        manifest.finished_at = datetime.now(UTC).isoformat()
        storage.update_manifest(path, manifest)
        raise


if __name__ == "__main__":
    source = Path(sys.argv[1])
    if source.is_dir():
        scenario = storage.read_json(source / "scenario.json", schemas.Scenario)
        if scenario.scenario_id != storage.scenario_hash(scenario):
            raise ValueError("Scenario ID does not match the scenario hash")
        models = {name: storage.read_json(source / name / "model.json", schemas.ModelConfig) for name in MODELS}
    else:
        scenario, models = prepare(json.loads(source.read_text()))
    output = Path(sys.argv[2])
    output.mkdir(parents=True)  # Keep earlier results intact.
    storage.write_json(output / "scenario.json", scenario)
    storage.write_csv(output / "graph.csv", scenario.edges, schemas.EdgeSpec)
    storage.write_csv(output / "schedule.csv", scenario.schedule, schemas.ExposureSpec)
    # Anchor the revision to the installed source, even when invoked from another repository.
    git_dir = Path(__file__).resolve().parents[3] / ".git"
    try:
        revision = subprocess.check_output(["git", "--git-dir", str(git_dir), "rev-parse", "HEAD"],
                                           text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = "unknown"
    execution_id = uuid4().hex
    for name, model in models.items():
        _run(output / name, model, scenario, revision, execution_id)
