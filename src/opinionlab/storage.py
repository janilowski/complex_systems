import csv
import hashlib
import json
import os
import tempfile
from pathlib import Path

from .schemas import (
    InteractionResult,
    OpinionSnapshot,
    RunManifest,
    Scenario,
    StrictModel,
    is_stable_window,
    validate_snapshots,
)


def canonical_json(value: dict) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def content_hash(value: dict) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def scenario_hash(scenario: Scenario) -> str:
    return content_hash(scenario.model_dump(mode="json", exclude={"scenario_id"}))


def prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def create_immutable_json(path: str | Path, record: StrictModel) -> None:
    with Path(path).open("x", encoding="utf-8") as file:
        file.write(record.model_dump_json(indent=2))
        file.write("\n")


def write_json(path: str | Path, record: StrictModel) -> None:
    create_immutable_json(path, record)


def write_json_atomic(path: str | Path, record: StrictModel) -> None:
    path = Path(path)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as file:
            temporary_path = Path(file.name)
            file.write(record.model_dump_json(indent=2) + "\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def append_jsonl(path: str | Path, record: StrictModel) -> None:
    line = (record.model_dump_json() + "\n").encode("utf-8")
    with Path(path).open("a+b") as file:
        file.seek(0, os.SEEK_END)
        if file.tell():
            file.seek(-1, os.SEEK_END)
            if file.read(1) != b"\n":
                raise ValueError(
                    "JSONL ends with an uncommitted record; recover it first"
                )
        file.write(line)
        file.flush()
        os.fsync(file.fileno())


def recover_jsonl[T: StrictModel](path: str | Path, model: type[T]) -> list[T]:
    records = []
    with Path(path).open("r+b") as file:
        while True:
            position = file.tell()
            line = file.readline()
            if not line:
                break
            if not line.endswith(b"\n"):
                file.truncate(position)
                file.flush()
                os.fsync(file.fileno())
                break
            records.append(model.model_validate_json(line))
    return records


def update_manifest(
    path: str | Path, manifest: RunManifest, scenario: Scenario | None = None
) -> None:
    path = Path(path)
    previous = read_json(path, RunManifest)
    if previous.status != "running":
        raise ValueError("only a running manifest can be updated")
    excluded = {"status", "finished_at", "stopped_after_sweep"}
    if previous.model_dump(exclude=excluded) != manifest.model_dump(exclude=excluded):
        raise ValueError("only completion metadata can change")
    if manifest.stopped_after_sweep is not None and manifest.status != "completed":
        raise ValueError("only a completed run can record an early stop")
    if manifest.status != "running" and manifest.finished_at is None:
        raise ValueError("finished run requires finished_at")
    if manifest.status == "completed":
        if scenario is None:
            raise ValueError("completion requires the scenario")
        snapshots = read_csv(path.parent / "snapshots.csv", OpinionSnapshot)
        validate_snapshots(snapshots, scenario, manifest)
        events = read_jsonl(path.parent / "events.jsonl", InteractionResult)
        previous_id = 0
        for event in events:
            if (
                event.run_id != manifest.run_id
                or event.scenario_id != scenario.scenario_id
                or event.status == "failed"
                or max(event.source, event.target) >= scenario.n_agents
                or event.sweep > scenario.n_sweeps
                or event.event_id <= previous_id
            ):
                raise ValueError("event does not match the completed run")
            previous_id = event.event_id
        # Native models generate their own contacts; matched runs replay the schedule.
        if manifest.model.protocol_mode == "matched_exposure":
            if len(events) != manifest.observed_sweeps(scenario) * scenario.exposures_per_sweep:
                raise ValueError("completion requires all scheduled events")
            for event, exposure in zip(events, scenario.schedule):
                if (event.event_id, event.sweep, event.source, event.target) != (
                    exposure.event_id, exposure.sweep, exposure.source, exposure.target
                ):
                    raise ValueError("event does not match the scheduled exposure")
        if manifest.stopped_after_sweep is not None:
            window = manifest.model.parameters["stop_after_unchanged"]
            opinions = {row.agent_id: row.opinion_norm for row in snapshots if row.sweep == manifest.stopped_after_sweep}
            if not is_stable_window(events[-window:], opinions):
                raise ValueError("early stop requires an unchanged window with the required contacts")
    write_json_atomic(path, manifest)


def read_json[T: StrictModel](path: str | Path, model: type[T]) -> T:
    return model.model_validate_json(Path(path).read_text(encoding="utf-8"))


def write_jsonl(path: str | Path, records: list[StrictModel]) -> None:
    with Path(path).open("x", encoding="utf-8") as file:
        file.writelines(record.model_dump_json() + "\n" for record in records)


def read_jsonl[T: StrictModel](path: str | Path, model: type[T]) -> list[T]:
    with Path(path).open(encoding="utf-8") as file:
        records = []
        for line in file:
            if not line.endswith("\n"):
                raise ValueError("JSONL ends with an uncommitted record")
            records.append(model.model_validate_json(line))
        return records


def write_csv[T: StrictModel](
    path: str | Path, records: list[T], model: type[T]
) -> None:
    rows = []
    for record in records:
        row = model.model_validate(record.model_dump()).model_dump(mode="json")
        if any(isinstance(value, (dict, list)) for value in row.values()):
            raise ValueError("CSV records must contain scalar fields")
        rows.append(row)
    with Path(path).open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(model.model_fields))
        writer.writeheader()
        writer.writerows(rows)


def read_csv[T: StrictModel](path: str | Path, model: type[T]) -> list[T]:
    properties = model.model_json_schema()["properties"]
    records = []
    with Path(path).open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != list(model.model_fields):
            raise ValueError("CSV columns do not match the model")
        for row in reader:
            values = {}
            for name, value in row.items():
                schema = properties[name]
                alternatives = schema.get("anyOf", [schema])
                nullable = any(item.get("type") == "null" for item in alternatives)
                if value == "" and nullable:
                    values[name] = None
                elif any(item.get("type") == "string" for item in alternatives):
                    values[name] = value
                elif value in ("True", "False"):
                    values[name] = value == "True"
                else:
                    values[name] = json.loads(value)
            records.append(model.model_validate(values))
    return records
