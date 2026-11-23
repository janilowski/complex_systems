import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from opinionlab.models.base import prepare, simulate, snapshots
from opinionlab.schemas import OpinionSnapshot, Scenario
from opinionlab.storage import (
    content_hash,
    read_csv,
    read_json,
    scenario_hash,
    write_csv,
    write_json,
)


class ClassicalProtocolTests(unittest.TestCase):
    def setUp(self):
        config = json.loads(Path("examples/classical.json").read_text())
        config["scenario"].update(n_agents=2, n_sweeps=1, exposures_per_sweep=2,
                                  network_params={"n": 2, "p": 1})
        config["models"]["deffuant"]["parameters"].update(epsilon=2.1, mu=0.5)
        config["models"]["hk"]["parameters"]["epsilon"] = 2.1
        config["models"]["baumann"]["parameters"]["m"] = 1
        self.scenario, self.models = prepare(config)
        for agent, raw, category in zip(self.scenario.agents, (0.0, 1.0), (0, 2)):
            agent.initial_raw, agent.initial_bin, agent.initial_norm = raw, category, category / 2
        self.scenario.scenario_id = scenario_hash(self.scenario)
        self.models["baumann"].parameters.update(activity=[0.0, 0.0], K=0.0)

    def test_shared_pilot_schedule_gives_every_agent_both_roles(self):
        classical, _ = prepare(json.loads(Path("examples/classical.json").read_text()))
        llm = read_json("scenarios/llm-classical.json", Scenario)
        self.assertEqual(classical.schedule, llm.schedule)
        self.assertEqual(llm.scenario_id, scenario_hash(llm))

        agents = set(range(llm.n_agents))
        self.assertEqual({event.target for event in llm.schedule}, agents)
        self.assertEqual({event.source for event in llm.schedule}, agents)

    def test_shared_json_and_csv_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, record in {"scenario": self.scenario, **self.models}.items():
                path = root / f"{name}.json"
                write_json(path, record)
                self.assertEqual(read_json(path, type(record)), record)
            rows = list(snapshots(self.models["hk"], self.scenario, "test"))
            write_csv(root / "snapshots.csv", rows, OpinionSnapshot)
            self.assertEqual(read_csv(root / "snapshots.csv", OpinionSnapshot), rows)
            self.assertEqual(len(rows), 4)

    def test_legacy_scenario_hash_without_native_seeds(self):
        values = self.scenario.model_dump(mode="json", exclude={"scenario_id"})
        values["seeds"].pop("activity")
        values["seeds"].pop("dynamics")
        scenario = Scenario.model_validate({**values, "scenario_id": "pending"})
        self.assertEqual(scenario_hash(scenario), content_hash(values))

    def test_quantizer_boundaries_and_unbounded_raw(self):
        for raw, category in zip((-2.0, -0.75, -0.25, 0.25, 0.75, 2.0), (-2, -1, 0, 1, 2, 2)):
            for agent in self.scenario.agents:
                agent.initial_raw, agent.initial_bin, agent.initial_norm = raw, category, category / 2
            rows = list(snapshots(self.models["hk"], self.scenario, "test"))
            for row in rows:
                self.assertEqual(row.opinion_raw, raw)
                self.assertEqual(row.opinion_bin, category)
                self.assertEqual(row.opinion_norm, category / 2)

    def test_native_contact_update_and_change_counts(self):
        expected = {"deffuant": [[2, 2], [2, 2], [1, 1]],
                    "hk": [[1, 1], [1, 1], [1, 1]],
                    "baumann": [[0, 0], [100, 100], [0, 100]]}
        for name, counts in expected.items():
            opinions, counters = list(simulate(self.models[name], self.scenario))[-1]
            np.testing.assert_array_equal(counters, counts)
            target = [0.0, np.exp(-1)] if name == "baumann" else [0.5, 0.5]
            np.testing.assert_allclose(opinions, target, atol=1e-9)
            rows = list(snapshots(self.models[name], self.scenario, "test"))[-2:]
            actual = [[getattr(row, field) for row in rows] for field in (
                "exposures_received_total", "updates_applied_total", "opinion_changes_total")]
            self.assertEqual(actual, counts)

    def test_agent_order_does_not_change_trajectory(self):
        expected = {name: np.array([x for x, _ in simulate(model, self.scenario)])
                    for name, model in self.models.items()}
        self.scenario.agents.reverse()
        for name, model in self.models.items():
            actual = np.array([x for x, _ in simulate(model, self.scenario)])
            np.testing.assert_array_equal(actual, expected[name])


if __name__ == "__main__":
    unittest.main()
