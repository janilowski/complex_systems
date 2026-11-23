import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from pydantic import ValidationError

from opinionlab import storage
from opinionlab.llm.agent import load_prompts
from opinionlab.llm.schemas import Message, ReviewReply, TrajectoryRow, WriteReply
from opinionlab.llm.simulation import ExchangeFailed, export, simulate
from opinionlab.schemas import InteractionResult, Opinion, Scenario


class ReplyTests(unittest.TestCase):
    def test_invalid_structured_replies(self):
        opinion = {"position": "support", "strength": 1}
        valid = {"text": "Popieram", "opinion": opinion}
        invalid = [
            {**valid, "opinion": {**opinion, "strength": value}}
            for value in ("1", 1.0, True, 0)
        ] + [
            {**valid, "opinion": {"position": "neutral", "strength": 1}},
            {**valid, "opinion": {**opinion, "position": "yes"}},
            {"text": "Popieram"},
            {**valid, "text": " "},
            {**valid, "extra": True},
        ]
        for schema in (WriteReply, ReviewReply):
            for reply in invalid:
                with self.subTest(schema=schema.__name__, reply=reply):
                    with self.assertRaises(ValidationError):
                        schema.model_validate(reply)


class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.manifest = SimpleNamespace(run_id="test")
        self.prompts = load_prompts(Path("prompts/llm"))
        self.scenario = storage.read_json("scenarios/llm-smoke.json", Scenario)

    def test_listener_updates_private_memory_and_replay(self):
        neutral = Opinion(position="neutral", strength=0)
        prompts = {}

        def respond(event_id, agent_id, role, prompt, expected):
            prompts[event_id, role] = prompt
            if role == "speaker":
                return WriteReply(text=f"Statement {event_id}.", opinion=expected)
            return ReviewReply(text=f"Reaction {event_id}.", opinion=neutral)

        simulate(self.scenario, self.prompts, self.directory, self.manifest, respond)

        # Agent 4 speaks at step 1, listens at step 3 and speaks again at step 4.
        self.assertIn("Statement 1.", prompts[3, "listener"])
        self.assertNotIn("Reaction 1.", prompts[3, "listener"])
        self.assertNotIn("Statement 2.", prompts[3, "listener"])
        self.assertIn("Reaction 3.", prompts[4, "speaker"])
        self.assertNotIn("Reaction 3.", prompts[4, "listener"])

        events = storage.read_jsonl(self.directory / "events.jsonl", InteractionResult)
        self.assertEqual(events[3].source_pre_raw, neutral.category)
        self.assertEqual([(e.source, e.target) for e in events],
                         [(e.source, e.target) for e in self.scenario.schedule])

        export(self.directory, self.directory, self.scenario, self.manifest)
        trajectory = storage.read_csv(self.directory / "trajectory.csv", TrajectoryRow)
        states = {a.agent_id: a.initial_opinion for a in self.scenario.agents}
        last_update = dict.fromkeys(states)
        self.assertEqual(len(trajectory), (len(events) + 1) * len(states))
        for row in trajectory:
            target = events[row.event_id - 1].target if row.event_id else None
            if row.agent_id == target:
                states[target] = neutral
                last_update[target] = row.event_id
            self.assertEqual((row.position, row.strength),
                             (states[row.agent_id].position, states[row.agent_id].strength))
            self.assertEqual(row.updated, row.agent_id == target)
            self.assertEqual(row.last_update_event_id, last_update[row.agent_id])

        rebuilt = self.directory / "rebuilt"
        rebuilt.mkdir()
        export(self.directory, rebuilt, self.scenario, self.manifest)
        for name in ("trajectory.csv", "snapshots.csv", "updates.jsonl"):
            self.assertEqual((self.directory / name).read_bytes(), (rebuilt / name).read_bytes())

    def test_failed_listener_leaves_previous_exchange_committed(self):
        neutral = Opinion(position="neutral", strength=0)
        replies = Mock(side_effect=[
            WriteReply(text="First statement", opinion=self.scenario.agents[4].initial_opinion),
            ReviewReply(text="Accepted reaction", opinion=neutral),
            WriteReply(text="Second statement", opinion=self.scenario.agents[2].initial_opinion),
            RuntimeError("listener failed"),
        ])
        with self.assertRaisesRegex(ExchangeFailed, "Event 2: listener failed"):
            simulate(self.scenario, self.prompts, self.directory, self.manifest, replies)

        events = storage.read_jsonl(self.directory / "events.jsonl", InteractionResult)
        messages = storage.read_jsonl(self.directory / "messages.jsonl", Message)
        self.assertEqual([e.event_id for e in events], [1])
        self.assertEqual([m.text for m in messages], ["First statement", "Accepted reaction"])
        failure = storage.read_json(self.directory / "failed_event.json", InteractionResult)
        self.assertEqual((failure.event_id, failure.status, failure.error_code),
                         (2, "failed", "listener failed"))
