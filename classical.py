"""Small classical baselines; see docs/CLASSICAL.md for model conventions."""

import json
import sys
from pathlib import Path
from uuid import uuid4

import networkx as nx
import numpy as np

from opinionlab.schemas import (
    OPINION_THRESHOLDS,
    ModelConfig,
    OpinionSnapshot,
    Scenario,
)
from opinionlab.storage import read_json, scenario_hash, write_csv, write_json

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


def prepare(config) -> tuple[Scenario, dict[str, ModelConfig]]:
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
    opinions = np.random.default_rng(seeds["opinions"]).uniform(-1, 1, n)
    bins = np.searchsorted(OPINION_THRESHOLDS, opinions, side="right") - 2
    scenario = Scenario(
        schema_version="1", scenario_id="", topic=config["topic"],
        n_agents=n, n_sweeps=config["rounds"], exposures_per_sweep=n if edges else 0,
        network_type=kind.upper(), network_params=network,
        initialization_type="uniform", interaction_policy="uniform_edge",
        seeds={"network": seeds["network"], "initialization": seeds["opinions"],
                   "interaction": seeds["schedule"], "llm": 0,
                   "activity": seeds["activity"], "dynamics": seeds["dynamics"]},
        agents=[{"agent_id": i, "persona_id": "none", "initial_raw": float(x),
                     "initial_bin": int(category), "initial_norm": int(category) / 2,
                     "block_id": graph.nodes[i].get("block")}
                for i, (x, category) in enumerate(zip(opinions, bins))],
        edges=[{"source": i, "target": j} for i, j in edges],
        schedule=[{"event_id": t * n + k + 1, "sweep": t + 1, "event_in_sweep": k, "source": i, "target": j}
                  for t, pairs in enumerate(schedule) for k, (i, j) in enumerate(pairs)],
    )
    scenario.scenario_id = scenario_hash(scenario)
    models = {}
    for family in MODELS:
        parameters = config[family].copy()
        if family == "baumann":
            parameters["reciprocity"] = parameters.pop("r")
            parameters.update(activity=activity.tolist(), integration_steps=round(1 / params["dt"]))
        models[family] = ModelConfig(model_family=family,
            model_variant="activity_driven" if family == "baumann" else "network",
            protocol_mode="native_dynamics", parameters=parameters, implementation_version="classical-v1")
    return scenario, models


def simulate(model: ModelConfig, scenario: Scenario):
    if model.protocol_mode != "native_dynamics" or model.model_family not in MODELS:
        raise ValueError("This pilot implements native classical dynamics")
    params = model.parameters
    x = np.array([a.initial_raw if a.initial_raw is not None else a.initial_norm
                  for a in sorted(scenario.agents, key=lambda agent: agent.agent_id)])
    graph = nx.empty_graph(len(x))
    graph.add_edges_from((edge.source, edge.target) for edge in scenario.edges)
    adjacency = nx.to_numpy_array(graph, dtype=bool)
    seed = scenario.seeds.dynamics
    rng = np.random.default_rng(scenario.seeds.interaction if seed is None else seed)
    exposures, updates, changes = np.zeros((3, len(x)), dtype=int)
    yield x, np.array([exposures, updates, changes])
    for sweep in range(scenario.n_sweeps):
        if model.model_family == "deffuant":
            start = sweep * scenario.exposures_per_sweep
            for event in scenario.schedule[start:start + scenario.exposures_per_sweep]:
                i, j = event.source, event.target
                before = x[[i, j]].copy()
                exposures[[i, j]] += 1
                updates[[i, j]] += abs(x[i] - x[j]) < params["epsilon"]
                x = deffuant(x, [(i, j)], params["epsilon"], params["mu"])
                changes[[i, j]] += x[[i, j]] != before
        elif model.model_family == "hk":
            before = x
            exposures += adjacency.sum(axis=1)
            updates += 1
            x = hk(x, adjacency, params["epsilon"])
            changes += x != before
        else:
            if not np.isclose(params["integration_steps"] * params["dt"], 1):
                raise ValueError("Integration steps must span one time unit")
            for _ in range(params["integration_steps"]):
                before = x
                active = contacts(x, params["activity"], rng, params["m"], params["beta"],
                                  params["reciprocity"], params["distance_floor"])
                exposures += active.sum(axis=1).astype(int)
                updates += 1
                x = baumann(x, active, params["K"], params["alpha"], params["dt"])
                changes += x != before
        yield x, np.array([exposures, updates, changes])


def snapshots(model, scenario, run_id):
    for sweep, (opinions, counts) in enumerate(simulate(model, scenario)):
        bins = np.searchsorted(OPINION_THRESHOLDS, opinions, side="right") - 2
        for i, (x, category) in enumerate(zip(opinions, bins)):
            yield OpinionSnapshot(
                run_id=run_id, scenario_id=scenario.scenario_id, sweep=sweep, agent_id=i,
                opinion_raw=float(x), opinion_bin=int(category), opinion_norm=int(category) / 2,
                observation_method="classic_quantizer" if sweep else "initial_assignment",
                exposures_received_total=int(counts[0, i]), updates_applied_total=int(counts[1, i]),
                opinion_changes_total=int(counts[2, i]))


if __name__ == "__main__":
    source = Path(sys.argv[1])
    if source.is_dir():
        scenario = read_json(source / "scenario.json", Scenario)
        models = {name: read_json(source / name / "model.json", ModelConfig) for name in MODELS}
    else:
        scenario, models = prepare(json.loads(source.read_text()))
    output = Path(sys.argv[2])
    output.mkdir(parents=True)  # Keep earlier results intact.
    write_json(output / "scenario.json", scenario)
    for name, model in models.items():
        directory = output / name
        directory.mkdir()
        write_json(directory / "model.json", model)
        write_csv(directory / "snapshots.csv", list(snapshots(model, scenario, uuid4().hex)), OpinionSnapshot)
