import json
import tempfile
import unittest
from pathlib import Path

from opinionlab import storage
from opinionlab.analysis import classifier
from opinionlab.schemas import LLMMessage, Scenario


class ClassifierTests(unittest.TestCase):
    def test_only_reactions_get_topic_specific_scores_from_text(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        scenario = storage.read_json("scenarios/llm-smoke.json", Scenario)
        storage.write_json(directory / "scenario.json", scenario)
        source = directory / "messages.jsonl"
        reaction = LLMMessage(
            message_id="1-reaction",
            run_id="run",
            event_id=1,
            agent_id=1,
            message_type="reaction",
            text="I oppose the proposal.",
            stance_self_reported=2,
        )
        utterance = reaction.model_copy(
            update={
                "message_id": "1-utterance",
                "message_type": "utterance",
                "text": "Other text.",
            }
        )
        storage.write_jsonl(source, [utterance, reaction])
        original = source.read_bytes()

        def model(texts, candidate_labels, **kwargs):
            self.assertEqual(texts, [reaction.text])
            self.assertTrue(
                all(scenario.topic.statement in label for label in candidate_labels)
            )
            support, neutral, oppose = candidate_labels
            return [
                {
                    "sequence": reaction.text,
                    "labels": [oppose, neutral, support],
                    "scores": [0.846, 0.1, 0.054],
                }
            ]

        output = classifier.classify_run(directory, model)
        scores = json.loads(output.read_text(encoding="utf-8"))["scores"]
        self.assertEqual(
            scores,
            [
                {
                    "message_id": "1-reaction",
                    "run_id": "run",
                    "event_id": 1,
                    "agent_id": 1,
                    "stance_classified": -0.79,
                }
            ],
        )
        self.assertEqual(source.read_bytes(), original)
