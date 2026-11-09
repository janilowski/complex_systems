"""Small classical baselines; see docs/CLASSICAL.md for model conventions."""

import json
import sys
from pathlib import Path

import networkx as nx
import numpy as np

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
    rng = np.random.default_rng(seeds["schedule"])
    schedule = [[edges[k] for k in rng.integers(len(edges), size=n)] if edges else []
                for _ in range(config["rounds"])]
    q = 1 - params["gamma"]
    low = params["activity_min"] ** q
    activity = (low + np.random.default_rng(seeds["activity"]).random(n) * (1 - low)) ** (1 / q)
    return {"config": config, "edges": edges,
            "opinions": np.random.default_rng(seeds["opinions"]).uniform(-1, 1, n).tolist(),
            "schedule": schedule, "activity": activity.tolist()}


def simulate(model, scenario):
    config = scenario["config"]
    params, b = config[model], config["baumann"]
    x = np.array(scenario["opinions"], dtype=float)
    substeps = round(1 / b["dt"])
    if b["dt"] <= 0 or not np.isclose(substeps * b["dt"], 1):
        raise ValueError("dt must divide one time unit")
    graph = nx.empty_graph(len(x))
    graph.add_edges_from(scenario["edges"])
    adjacency = nx.to_numpy_array(graph, dtype=bool)
    rng = np.random.default_rng(config["seeds"]["dynamics"])
    yield x
    for sweep in range(config["rounds"]):
        if model == "deffuant":
            x = deffuant(x, scenario["schedule"][sweep], **params)
        elif model == "hk":
            x = hk(x, adjacency, **params)
        else:
            for _ in range(substeps):
                active = contacts(x, scenario["activity"], rng, b["m"], b["beta"],
                                  b["r"], b["distance_floor"])
                x = baumann(x, active, b["K"], b["alpha"], b["dt"])
        yield x


if __name__ == "__main__":
    source = json.loads(Path(sys.argv[1]).read_text())
    scenario = source if "opinions" in source else prepare(source)
    output = Path(sys.argv[2])
    output.mkdir(parents=True)  # Keep earlier results intact.
    (output / "scenario.json").write_text(json.dumps(scenario, indent=2) + "\n")
    for model in MODELS:
        np.savetxt(output / f"{model}.csv", list(simulate(model, scenario)), delimiter=",")
