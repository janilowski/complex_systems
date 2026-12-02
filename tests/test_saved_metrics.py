import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from opinionlab import schemas, storage
from opinionlab.analysis.__main__ import _contacts, _neighbor_correlation, analyze
from opinionlab.models.base import prepare, snapshots


class SavedMetricsTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.run = root / "hk"
        self.run.mkdir()
        config = json.loads(Path("examples/classical.json").read_text())
        config["scenario"]["n_sweeps"] = 1
        self.scenario, self.models = prepare(config)
        storage.write_json(root / "scenario.json", self.scenario)
        storage.write_json(self.run / "model.json", self.models["hk"])
        self.rows = list(snapshots(self.models["hk"], self.scenario, "run"))

    def test_classical_and_llm_formats(self):
        csv = self.run / "snapshots.csv"
        storage.write_csv(csv, self.rows, schemas.OpinionSnapshot)
        output = self.run / "classical.csv"
        cmd = [sys.executable, "-m", "opinionlab.analysis", self.run, output]
        classical = json.loads(subprocess.check_output(cmd, text=True))
        metrics = storage.read_csv(output, schemas.MetricRow)
        self.assertEqual({row.sweep for row in metrics}, {0, 1})

        # LLM runs keep the scenario and manifest beside their snapshots.
        scenario = self.scenario.model_dump(mode="json", exclude={"scenario_id"})
        scenario["agents"][0]["persona_text"] = "Example persona"
        scenario_id = storage.content_hash(scenario)
        directory = self.run.parent / "llm"
        directory.mkdir()
        (directory / "scenario.json").write_text(json.dumps({**scenario, "scenario_id": scenario_id}))
        model = schemas.ModelConfig(
            model_family="llm", model_variant="local", protocol_mode="matched_exposure", implementation_version="1",
            parameters={"temperature": 0, "memory_type": "cumulative", "memory_policy": "all",
                        "max_events": 20, "include_own_messages": True, "persona_condition": "distinct"})
        manifest = schemas.RunManifest(
            schema_version="1", run_id="run", scenario_id=scenario_id, model=model, repetition_id=0,
            execution_id="test", status="completed", started_at="2026-01-01T12:00:00Z",
            finished_at="2026-01-01T12:01:00Z", git_commit="test", python_version="3.13", package_versions={},
            scenario_hash=scenario_id, model_config_hash=storage.content_hash(model.model_dump(mode="json")), prompt_hashes={})
        storage.write_json(directory / "manifest.json", manifest)
        for row in self.rows:
            row.scenario_id = scenario_id
            if row.sweep:
                row.observation_method = "llm_self_report"
        storage.write_csv(directory / "snapshots.csv", self.rows, schemas.OpinionSnapshot)
        self.assertEqual(analyze(directory, directory / "llm.csv"), {**classical, "scenario_id": scenario_id})
        self.assertEqual(storage.read_csv(directory / "llm.csv", schemas.MetricRow),
                         [m.model_copy(update={"scenario_id": scenario_id}) for m in metrics])

    def test_network_correlation_omits_isolates_and_undefined_values(self):
        bins = np.array([-2, 0, 1, 2, 2])
        contacts = {(0, 1), (1, 0), (1, 2), (2, 1), (2, 3), (3, 2)}
        value, n = _neighbor_correlation(bins, contacts)
        self.assertAlmostEqual(value, np.corrcoef(bins[:4], [0, -0.5, 1, 1])[0, 1])
        self.assertEqual(n, 4)
        self.assertEqual(_neighbor_correlation(bins, []), (None, 0))
        self.assertEqual(_neighbor_correlation(np.zeros(5), contacts), (None, 4))
        self.assertEqual(_neighbor_correlation(bins, {(0, 1), (0, 2)}), (None, 2))
        value, n = _neighbor_correlation(np.array([np.nan, 0, 0.56]), contacts={(0, 1), (1, 2), (2, 1)})
        self.assertAlmostEqual(value, -1.0)
        self.assertEqual(n, 2)

    def test_blind_scores_keep_undecided_separate_from_zero(self):
        model = schemas.ModelConfig(model_family="llm", model_variant="local", protocol_mode="matched_exposure",
            implementation_version="1", parameters={"temperature": 0, "memory_type": "cumulative", "memory_policy": "all",
            "max_events": 20, "include_own_messages": True, "persona_condition": "distinct", "blind_start": True})
        storage.write_json_atomic(self.run / "model.json", model)
        for row in self.rows:
            row.observation_method = "llm_self_report"
            score = {0: 0.0, 1: 0.56}.get(row.agent_id) if row.sweep == 0 else None
            row.opinion_norm = row.opinion_raw = score
            row.opinion_bin = None if score is None else int(score > 0)
        storage.write_csv(self.run / "snapshots.csv", self.rows, schemas.OpinionSnapshot)
        output = self.run / "metrics.csv"
        summary = analyze(self.run, output)
        metrics = {(r.sweep, r.metric_name): r for r in storage.read_csv(output, schemas.MetricRow)}
        self.assertEqual((metrics[0, "mean"].metric_value, metrics[0, "mean"].n_valid_agents), (0.28, 2))
        self.assertEqual(metrics[0, "share_undecided"].metric_value, (self.scenario.n_agents - 2) / self.scenario.n_agents)
        self.assertIsNone(metrics[1, "mean"].metric_value)
        self.assertEqual(metrics[1, "share_undecided"].metric_value, 1)
        self.assertEqual(summary["n_undecided"], self.scenario.n_agents)
        self.assertNotIn("regime", summary)

    def test_native_baumann_uses_unique_directed_contacts(self):
        model = self.models["baumann"]
        self.assertFalse(_contacts(self.run, self.scenario, model, "run").get(1))
        events = [schemas.InteractionResult(run_id="run", scenario_id=self.scenario.scenario_id,
            sweep=1, event_id=i, source=source, target=1, source_pre_norm=0, target_pre_norm=0,
            status="ok", exposure_delivered=True) for i, source in enumerate([0, 0, 2], 1)]
        storage.write_jsonl(self.run / "events.jsonl", events)
        self.assertEqual(_contacts(self.run, self.scenario, model, "run")[1], {(0, 1), (2, 1)})

    def test_rejects_partial_duplicate_and_mixed_snapshots(self):
        mixed = self.rows[0].model_copy(update={"run_id": "elsewhere"})
        for rows in (self.rows[:-1], [self.rows[1], *self.rows[1:]], [mixed, *self.rows[1:]]):
            csv = self.run / "snapshots.csv"
            storage.write_csv(csv, rows, schemas.OpinionSnapshot)
            with self.assertRaises(ValueError):
                analyze(self.run, self.run / "invalid.csv")
            csv.unlink()
