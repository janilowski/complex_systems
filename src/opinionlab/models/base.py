from itertools import count

import networkx as nx
import numpy as np

from opinionlab import schemas, storage

from .baumann import baumann, contacts
from .deffuant import deffuant
from .hk import hk

MODELS = ("deffuant", "hk", "baumann")


def prepare(config) -> tuple[schemas.Scenario, dict[str, schemas.ModelConfig]]:
    base = config["scenario"]
    if (base["initialization_type"], base["interaction_policy"]) != ("uniform", "uniform_edge"):
        raise ValueError("This pilot generates uniform opinions and samples edges uniformly")
    models = {name: schemas.ModelConfig.model_validate(value) for name, value in config["models"].items()}
    seeds, params = base["seeds"], models["baumann"].parameters
    graph = {"ER": nx.erdos_renyi_graph, "WS": nx.watts_strogatz_graph,
             "SBM": nx.stochastic_block_model}[base["network_type"]](seed=seeds["network"], **base["network_params"])
    n, edges = len(graph), list(graph.edges())
    rng = np.random.default_rng(seeds["interaction"])
    # Draw roles independently so the classical pilot keeps the same pairs.
    role_rng = rng.spawn(1)[0]
    exposures = base["exposures_per_sweep"] if edges else 0
    schedule = []
    for _ in range(base["n_sweeps"]):
        pairs = [edges[k] for k in rng.integers(len(edges), size=exposures)] if edges else []
        schedule.append([pair[::-1] if role_rng.integers(2) else pair for pair in pairs])

    q = 1 - params["gamma"]
    low = params["activity_min"] ** q
    params["activity"] = ((low + np.random.default_rng(seeds["activity"]).random(n) * (1 - low)) ** (1 / q)).tolist()
    opinions = np.random.default_rng(seeds["initialization"]).uniform(-1, 1, n)
    bins = np.searchsorted(schemas.OPINION_THRESHOLDS, opinions, side="right") - 2
    scenario = schemas.Scenario(
        **{**base, "scenario_id": "", "exposures_per_sweep": exposures},
        agents=[{"agent_id": i, "persona_id": "none", "initial_raw": float(x),
                     "initial_bin": int(category), "initial_norm": int(category) / 2,
                     "block_id": graph.nodes[i].get("block")}
                for i, (x, category) in enumerate(zip(opinions, bins))],
        edges=[{"source": i, "target": j} for i, j in edges],
        schedule=[{"event_id": t * exposures + k + 1, "sweep": t + 1, "event_in_sweep": k, "source": i, "target": j}
                  for t, pairs in enumerate(schedule) for k, (i, j) in enumerate(pairs)],
    )
    scenario.scenario_id = storage.scenario_hash(scenario)
    return scenario, models


def simulate(model: schemas.ModelConfig, scenario: schemas.Scenario, record_contact=None):
    if model.protocol_mode != "native_dynamics" or model.model_family not in MODELS:
        raise ValueError("This pilot implements native classical dynamics")
    params = model.parameters
    if any(a.initial_raw is None and a.initial_norm is None for a in scenario.agents):
        raise ValueError("Classical dynamics require a numeric initial opinion for every agent")
    x = np.array([a.initial_raw if a.initial_raw is not None else a.initial_norm
                  for a in sorted(scenario.agents, key=lambda agent: agent.agent_id)])
    graph = nx.empty_graph(len(x))
    graph.add_edges_from((edge.source, edge.target) for edge in scenario.edges)
    adjacency = nx.to_numpy_array(graph, dtype=bool)
    seed = scenario.seeds.dynamics
    rng = np.random.default_rng(scenario.seeds.interaction if seed is None else seed)
    exposures, updates, changes = np.zeros((3, len(x)), dtype=int)
    native_ids = count(1)
    yield x, np.array([exposures, updates, changes])
    for sweep in range(scenario.n_sweeps):
        if model.model_family == "deffuant":
            start = sweep * scenario.exposures_per_sweep
            for event in scenario.schedule[start:start + scenario.exposures_per_sweep]:
                i, j = event.source, event.target
                before = x[[i, j]].copy()
                exposures[[i, j]] += 1
                compatible = abs(x[i] - x[j]) < params["epsilon"]
                updates[[i, j]] += compatible
                if record_contact is not None:
                    record_contact(event.event_id, event.sweep, i, j, x, compatible)
                x = deffuant(x, [(i, j)], params["epsilon"], params["mu"])
                changes[[i, j]] += x[[i, j]] != before
        else:
            if model.model_family == "baumann" and not np.isclose(params["integration_steps"] * params["dt"], 1):
                raise ValueError("Integration steps must span one time unit")
            for _ in range(params.get("integration_steps", 1)):
                before = x
                active = adjacency if model.model_family == "hk" else contacts(
                    x, params["activity"], rng, params["m"], params["beta"], params["reciprocity"], params["distance_floor"])
                if record_contact is not None:
                    # A[target, source] is the influence received before this update.
                    for target, source in zip(*active.nonzero()):
                        compatible = (abs(x[source] - x[target]) <= params["epsilon"]
                                      if model.model_family == "hk" else None)
                        record_contact(next(native_ids), sweep + 1, source, target, x, compatible)
                exposures += active.sum(axis=1).astype(int)
                updates += 1
                x = (hk(x, active, params["epsilon"]) if model.model_family == "hk"
                     else baumann(x, active, params["K"], params["alpha"], params["dt"]))
                changes += x != before
        yield x, np.array([exposures, updates, changes])


def snapshots(model, scenario, run_id, record_contact=None):
    for sweep, (opinions, counts) in enumerate(simulate(model, scenario, record_contact)):
        bins = np.searchsorted(schemas.OPINION_THRESHOLDS, opinions, side="right") - 2
        for i, (x, category) in enumerate(zip(opinions, bins)):
            yield schemas.OpinionSnapshot(
                run_id=run_id, scenario_id=scenario.scenario_id, sweep=sweep, agent_id=i,
                opinion_raw=float(x), opinion_bin=int(category), opinion_norm=int(category) / 2,
                observation_method="classic_quantizer" if sweep else "initial_assignment",
                exposures_received_total=int(counts[0, i]), updates_applied_total=int(counts[1, i]),
                opinion_changes_total=int(counts[2, i]))
