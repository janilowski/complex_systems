import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from opinionlab.schemas import (
    AgentSpec,
    ExposureSpec,
    InteractionResult,
    ModelConfig,
    OpinionSnapshot,
    RunManifest,
    Scenario,
    ScoredOpinion,
    is_stable_window,
)
from opinionlab.storage import (
    content_hash,
    create_immutable_json,
    read_csv,
    read_json,
    scenario_hash,
    update_manifest,
    write_csv,
    write_jsonl,
)


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def make_run(self, mode):
        scenario = Scenario(
            schema_version="1", scenario_id="pending", n_agents=2, n_sweeps=1,
            exposures_per_sweep=1, network_type="ER", network_params={"p": 1},
            initialization_type="neutral", interaction_policy="saved_schedule",
            topic={"topic_id": "T", "statement": "Test", "language": "pl", "topic_type": "normative",
                       "positive_pole": "za", "negative_pole": "przeciw", "framing_id": "neutral"},
            seeds={"network": 1, "initialization": 2, "interaction": 3, "llm": 4},
            agents=[AgentSpec(agent_id=i, persona_id="neutral", initial_bin=0, initial_norm=0)
                    for i in range(2)],
            edges=[{"source": 0, "target": 1}],
            schedule=[ExposureSpec(event_id=1, sweep=1, event_in_sweep=0, source=0, target=1)],
        )
        scenario.scenario_id = scenario_hash(scenario)
        model = ModelConfig(
            model_family="baumann", model_variant="test", protocol_mode=mode,
            parameters={"K": 1, "alpha": 1, "beta": 0, "dt": 0.01, "integration_steps": 100,
                            "activity": [1, 1], "m": 1, "reciprocity": 0},
            implementation_version="test",
        )
        manifest = RunManifest(
            schema_version="1", run_id="run", scenario_id=scenario.scenario_id, model=model,
            repetition_id=0, execution_id="execution", status="running",
            started_at="2026-11-09T00:00:00Z", git_commit="test", python_version="3.13",
            package_versions={}, scenario_hash=scenario_hash(scenario),
            model_config_hash=content_hash(model.model_dump(mode="json")), prompt_hashes={},
        )
        create_immutable_json(self.directory / "manifest.json", manifest)
        snapshots = [OpinionSnapshot(
            run_id="run", scenario_id=scenario.scenario_id, sweep=sweep, agent_id=agent,
            opinion_bin=0, opinion_norm=0, opinion_raw=0,
            observation_method="initial_assignment" if sweep == 0 else "classic_quantizer",
            exposures_received_total=0, updates_applied_total=sweep, opinion_changes_total=0,
        ) for sweep in range(2) for agent in range(2)]
        write_csv(self.directory / "snapshots.csv", snapshots, OpinionSnapshot)
        return scenario, manifest.model_copy(update={
            "status": "completed", "finished_at": "2026-11-09T00:00:01Z",
        })

    def test_agent_accepts_assigned_opinion_without_llm_alignment(self):
        agent = AgentSpec(agent_id=0, persona_id="neutral", initial_bin=1, initial_norm=0.5)
        self.assertEqual(agent.initial_norm, 0.5)

    def test_scored_opinions_use_hundredths_and_shared_bin_boundaries(self):
        for score, category in ((None, None), (-1, -2), (-0.75, -1), (-0.25, 0),
                                (0, 0), (0.25, 1), (0.56, 1), (0.75, 2), (1, 2)):
            self.assertEqual(ScoredOpinion(score=score).category, category)
        for invalid in ("0.56", True, 0.561, -1.01, float("nan")):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                ScoredOpinion(score=invalid)

    def test_stability_distinguishes_undecided_zero_and_exact_scores(self):
        contacts = [InteractionResult(run_id="r", scenario_id="s", sweep=1, event_id=i + 1,
                    source=i, target=1 - i, source_pre_norm=x, target_pre_norm=y,
                    exposure_delivered=True, status="ok") for i, (x, y) in enumerate([(0.55, None), (None, 0.55)])]
        self.assertTrue(is_stable_window(contacts, {0: 0.55, 1: None}))
        self.assertFalse(is_stable_window(contacts, {0: 0.56, 1: None}))
        self.assertFalse(is_stable_window(contacts, {0: 0.55, 1: 0}))

    def test_initial_raw_survives_json_roundtrip(self):
        agent = AgentSpec(agent_id=0, persona_id="neutral", initial_bin=1,
                          initial_norm=0.5, initial_raw=0.37)
        create_immutable_json(self.directory / "agent.json", agent)
        self.assertEqual(read_json(self.directory / "agent.json", AgentSpec).initial_raw, 0.37)

    def test_scenario_can_have_no_exposures(self):
        scenario, _ = self.make_run("native_dynamics")
        values = scenario.model_dump()
        values.update(exposures_per_sweep=0, edges=[], schedule=[])
        self.assertEqual(Scenario.model_validate(values).schedule, [])

    def test_native_completion_accepts_actual_contacts(self):
        scenario, manifest = self.make_run("native_dynamics")
        event = InteractionResult(
            run_id="run", scenario_id=scenario.scenario_id, event_id=1, sweep=1,
            source=1, target=0, source_pre_norm=0, target_pre_norm=0,
            exposure_delivered=True, status="ok",
        )
        write_jsonl(self.directory / "events.jsonl", [event])
        update_manifest(self.directory / "manifest.json", manifest, scenario)
        self.assertEqual(read_json(self.directory / "manifest.json", RunManifest).status, "completed")

    def test_matched_completion_rejects_different_contacts(self):
        scenario, manifest = self.make_run("matched_exposure")
        event = InteractionResult(
            run_id="run", scenario_id=scenario.scenario_id, event_id=1, sweep=1,
            source=1, target=0, source_pre_norm=0, target_pre_norm=0,
            exposure_delivered=True, status="ok",
        )
        write_jsonl(self.directory / "events.jsonl", [event])
        with self.assertRaises(ValueError):
            update_manifest(self.directory / "manifest.json", manifest, scenario)
        self.assertEqual(read_json(self.directory / "manifest.json", RunManifest).status, "running")

    def test_matched_completion_requires_every_event(self):
        scenario, manifest = self.make_run("matched_exposure")
        write_jsonl(self.directory / "events.jsonl", [])
        with self.assertRaisesRegex(ValueError, "scheduled events"):
            update_manifest(self.directory / "manifest.json", manifest, scenario)

    def test_native_completion_validates_actual_events(self):
        scenario, manifest = self.make_run("native_dynamics")
        event = InteractionResult(
            run_id="run", scenario_id=scenario.scenario_id, event_id=1, sweep=1,
            source=1, target=0, source_pre_norm=0, target_pre_norm=0,
            exposure_delivered=True, status="ok",
        )
        invalid = [
            [event.model_copy(update={"status": "failed", "error_code": "backend"})],
            [event.model_copy(update={"run_id": "foreign"})],
            [event.model_copy(update={"sweep": 2})],
            [event.model_copy(update={"target": 2})],
            [event, event],
            [event.model_copy(update={"event_id": 2}), event],
        ]
        for events in invalid:
            with self.subTest(events=events):
                write_jsonl(self.directory / "events.jsonl", events)
                with self.assertRaises(ValueError):
                    update_manifest(self.directory / "manifest.json", manifest, scenario)
                (self.directory / "events.jsonl").unlink()

    def test_completed_run_requires_every_snapshot(self):
        root = self.directory
        for mode in ("matched_exposure", "native_dynamics"):
            with self.subTest(mode=mode):
                self.directory = root / mode
                self.directory.mkdir()
                scenario, manifest = self.make_run(mode)
                snapshots = read_csv(self.directory / "snapshots.csv", OpinionSnapshot)
                (self.directory / "snapshots.csv").unlink()
                write_csv(self.directory / "snapshots.csv", snapshots[:-1], OpinionSnapshot)
                write_jsonl(self.directory / "events.jsonl", [])
                with self.assertRaisesRegex(ValueError, "every snapshot"):
                    update_manifest(self.directory / "manifest.json", manifest, scenario)


if __name__ == "__main__":
    unittest.main()
