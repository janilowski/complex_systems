"""Measure one saved classical or LLM run."""

import argparse
import json
from collections import defaultdict
from operator import attrgetter
from pathlib import Path

import numpy as np

from opinionlab import schemas, storage

from .metrics import measure, summarize

VERSION = "opinion-v1"
UNITS = {"mean": "normalized_opinion", "variance": "normalized_opinion_squared",
         "group_count": "categories", "dominant_gap": "normalized_opinion",
         "camp_gap": "normalized_opinion", "bimodal": "boolean", "neighbor_correlation": "correlation"}


def _contacts(directory, scenario, model, run_id):
    if (model.model_family, model.protocol_mode) != ("baumann", "native_dynamics"):
        edges = {(edge.source, edge.target) for edge in scenario.edges}
        return dict.fromkeys(range(scenario.n_sweeps + 1), edges | {(j, i) for i, j in edges})

    # Native Baumann redraws its directed graph at each integration step.
    by_sweep = defaultdict(set)
    journal = directory / "events.jsonl"
    if journal.exists():
        for event in storage.read_jsonl(journal, schemas.InteractionResult):
            if (event.run_id != run_id or event.scenario_id != scenario.scenario_id
                    or event.sweep > scenario.n_sweeps or max(event.source, event.target) >= scenario.n_agents):
                raise ValueError("Contact does not belong to this run")
            if event.exposure_delivered:
                by_sweep[event.sweep].add((event.source, event.target))
    return by_sweep


def _neighbor_correlation(opinions, contacts):
    incoming = defaultdict(list)
    for source, target in contacts:
        if np.isfinite(opinions[source]) and np.isfinite(opinions[target]):
            incoming[target].append(opinions[source])
    n = len(incoming)
    if n < 2:
        return None, n
    own = opinions[list(incoming)]
    means = [np.mean(values) for values in incoming.values()]
    if np.ptp(own) == 0 or np.ptp(means) == 0:
        return None, n
    return float(np.corrcoef(own, means)[0, 1]), n


def analyze(directory, output):
    path = directory / "scenario.json"
    if not path.exists():
        path = directory.parent / "scenario.json"
    # LLM scenarios also carry persona fields, which these metrics do not use.
    scenario = schemas.Scenario.model_validate_json(path.read_bytes(), extra="ignore")
    manifest_path = directory / "manifest.json"
    manifest = storage.read_json(manifest_path, schemas.RunManifest) if manifest_path.exists() else None
    if manifest and (manifest.status != "completed" or manifest.scenario_id != scenario.scenario_id):
        raise ValueError("Expected a completed run of the saved scenario")
    model = manifest.model if manifest else storage.read_json(directory / "model.json", schemas.ModelConfig)

    rows = storage.read_csv(directory / "snapshots.csv", schemas.OpinionSnapshot)
    n = scenario.n_agents
    last_sweep = manifest.observed_sweeps(scenario) if manifest else scenario.n_sweeps
    if len(rows) != n * (last_sweep + 1):
        raise ValueError("Expected a snapshot for every agent and sweep")
    run_id = manifest.run_id if manifest else rows[0].run_id
    rows.sort(key=attrgetter("sweep", "agent_id"))
    for index, row in enumerate(rows):
        if (row.run_id != run_id or row.scenario_id != scenario.scenario_id
                or (row.sweep, row.agent_id) != divmod(index, n)):
            raise ValueError("Snapshot does not match this run, agent and sweep")
    blind = model.parameters.get("blind_start", False)
    version = "opinion-score-v1" if blind else VERSION
    field = "opinion_norm" if blind else "opinion_bin"
    history = np.array([getattr(row, field) for row in rows], dtype=float if blind else int).reshape(-1, n)
    contacts = _contacts(directory, scenario, model, run_id)
    metrics = []
    for sweep, opinions in enumerate(history):
        n_decided = n
        if blind:
            decided = opinions[np.isfinite(opinions)]
            n_decided = len(decided)
            values = {"mean": float(decided.mean()) if n_decided else None,
                      "variance": float(decided.var()) if n_decided else None,
                      "share_undecided": (n - n_decided) / n}
        else:
            values = measure(opinions)
        values["neighbor_correlation"], n_neighbors = _neighbor_correlation(opinions, contacts.get(sweep, ()))
        denominators = {"neighbor_correlation": n_neighbors, "share_undecided": n}
        for name, value in values.items():
            network = name == "neighbor_correlation"
            metrics.append(schemas.MetricRow(
                run_id=run_id, scenario_id=scenario.scenario_id, sweep=sweep, metric_version=version,
                metric_name=name, metric_value=value, unit="fraction" if name.startswith("share_") else UNITS[name],
                scope="network" if network else "population", n_valid_agents=denominators.get(name, n_decided),
            ))
    summary = {"n_decided": n_decided, "n_undecided": n - n_decided} if blind else summarize(history)
    if manifest and manifest.stopped_after_sweep is not None:
        summary["stopped_after_sweep"] = manifest.stopped_after_sweep
    storage.write_csv(output, metrics, schemas.MetricRow)
    return {"run_id": run_id, "scenario_id": scenario.scenario_id, "metric_version": version, **summary}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing snapshots.csv")
    parser.add_argument("output", type=Path, help="new metrics CSV file")
    args = parser.parse_args()
    print(json.dumps(analyze(args.directory, args.output)))
