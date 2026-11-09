"""Small classical baselines; see docs/CLASSICAL.md for model conventions."""

import argparse
import csv
import hashlib
import json
import platform
import subprocess
from pathlib import Path
from time import perf_counter

import networkx as nx
import numpy as np

SCHEMA_VERSION = 1
MODELS = ("deffuant", "hk", "baumann")


def deffuant(x, pairs, epsilon, mu):
    # Each pair compromises from the same pre-contact state.
    x = x.copy()
    for i, j in pairs:
        delta = x[j] - x[i]
        if abs(delta) < epsilon:
            x[i], x[j] = x[i] + mu * delta, x[j] - mu * delta
    return x


def hk(x, adjacency, epsilon):
    # Self-confidence keeps isolated agents defined; all rows use the old x.
    trusted = ((adjacency != 0) | np.eye(len(x), dtype=bool)) & (
        np.abs(x[:, None] - x) <= epsilon
    )
    return trusted @ x / trusted.sum(axis=1)


def contacts(x, activity, rng, m, beta, r, distance_floor):
    adjacency = np.zeros((len(x), len(x)))
    for i in np.flatnonzero(rng.random(len(x)) < activity):
        # A numerical floor resolves equal opinions; it is not in the paper.
        distance = np.maximum(np.abs(x - x[i]), distance_floor)
        weight = (distance / distance.min()) ** -beta
        weight[i] = 0
        partners = rng.choice(len(x), m, replace=False, p=weight / weight.sum())
        adjacency[partners, i] = 1
        adjacency[i, partners[rng.random(m) < r]] = 1
    return adjacency


def baumann(x, adjacency, K, alpha, dt):
    # Hold contacts fixed across RK4 stages; redraw only for the next step.
    def derivative(state):
        return -state + K * (adjacency @ np.tanh(alpha * state))

    k1 = derivative(x)
    k2 = derivative(x + dt * k1 / 2)
    k3 = derivative(x + dt * k2 / 2)
    k4 = derivative(x + dt * k3)
    return x + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6


def prepare(config):
    network = config["network"].copy()
    kind = network.pop("kind")
    seeds, params = config["seeds"], config["baumann"]
    graph = {"er": nx.erdos_renyi_graph, "ws": nx.watts_strogatz_graph,
             "sbm": nx.stochastic_block_model}[kind](seed=seeds["network"], **network)
    n, edges = len(graph), list(graph.edges())
    if n < 2 or config["rounds"] < 0:
        raise ValueError("Need at least two agents and nonnegative rounds")
    if not 0 < params["activity_min"] <= 1 or params["gamma"] <= 1:
        raise ValueError("Need 0 < activity_min <= 1 and gamma > 1")

    rng = np.random.default_rng(seeds["schedule"])
    schedule = [[edges[k] for k in rng.integers(len(edges), size=n)] if edges else []
                for _ in range(config["rounds"])]
    q = 1 - params["gamma"]
    low = params["activity_min"] ** q
    activity = (low + np.random.default_rng(seeds["activity"]).random(n) * (1 - low)) ** (1 / q)
    return {"schema_version": SCHEMA_VERSION, "config": config, "edges": edges,
            "opinions": np.random.default_rng(seeds["opinions"]).uniform(-1, 1, n).tolist(),
            "schedule": schedule, "activity": activity.tolist()}


def simulate(model, scenario, output):
    config = scenario["config"]
    params, b = config[model], config["baumann"]
    x = np.array(scenario["opinions"], dtype=float)
    n, rounds = len(x), config["rounds"]
    if scenario["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unknown scenario schema")
    if not 0 <= config["deffuant"]["mu"] <= 0.5 or min(
        config["deffuant"]["epsilon"], config["hk"]["epsilon"]
    ) < 0:
        raise ValueError("Need mu in [0, 0.5] and epsilon >= 0")
    if not (0 <= b["m"] < n and 0 <= b["r"] <= 1 and 0 < b["dt"] <= 1
            and b["distance_floor"] > 0 and min(b["K"], b["alpha"], b["beta"]) >= 0):
        raise ValueError("Invalid Baumann parameters")
    substeps = round(1 / b["dt"])
    if not np.isclose(substeps * b["dt"], 1):
        raise ValueError("dt must divide one time unit")

    graph = nx.Graph()
    graph.add_nodes_from(range(n))
    graph.add_edges_from(scenario["edges"])
    adjacency = nx.to_numpy_array(graph, dtype=bool)
    rng = np.random.default_rng(config["seeds"]["dynamics"])
    output.mkdir(parents=True)  # Refuse to overwrite earlier evidence.
    (output / "scenario.json").write_text(json.dumps(scenario, indent=2) + "\n")
    revision = subprocess.run(["git", "rev-parse", "HEAD"], check=False, capture_output=True, text=True)
    manifest = {"schema_version": SCHEMA_VERSION, "model": model, "status": "running",
                "network_mode": "activity_driven" if model == "baumann" else "static",
                "time_unit": {"deffuant": "N pair attempts", "hk": "synchronous update",
                              "baumann": "ODE time unit"}[model],
                "git_revision": revision.stdout.strip() or None,
                "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "python": platform.python_version(), "numpy": np.__version__,
                "networkx": nx.__version__}
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    started = perf_counter()
    with (output / "snapshots.csv").open("w", newline="") as snapshots, (
        output / "contacts.jsonl"
    ).open("w") as log:
        writer = csv.writer(snapshots)
        writer.writerow(["sweep", "agent_id", "opinion_raw"])
        for sweep in range(rounds + 1):
            writer.writerows((sweep, i, value) for i, value in enumerate(x))
            if sweep == rounds:
                break
            if model == "deffuant":
                x = deffuant(x, scenario["schedule"][sweep], **params)
            elif model == "hk":
                x = hk(x, adjacency, **params)
            else:
                for step in range(substeps):
                    active = contacts(x, scenario["activity"], rng, b["m"], b["beta"],
                                      b["r"], b["distance_floor"])
                    log.write(json.dumps({"step": sweep * substeps + step,
                                          "edges": np.argwhere(active).tolist()}) + "\n")
                    x = baumann(x, active, b["K"], b["alpha"], b["dt"])
            if not np.isfinite(x).all():
                raise ValueError("Non-finite opinions; run remains incomplete")
    manifest.update(status="complete", elapsed_seconds=perf_counter() - started)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", *MODELS))
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = json.loads(args.source.read_text())
    if args.command == "prepare":
        scenario = prepare(source)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x") as stream:
            stream.write(json.dumps(scenario, indent=2) + "\n")
    else:
        simulate(args.command, source, args.output)
