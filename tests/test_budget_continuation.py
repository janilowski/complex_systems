import json
import tempfile
import unittest
from decimal import Decimal
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

if not all(find_spec(name) for name in ("httpx", "langchain", "langsmith")):
    raise unittest.SkipTest("Continuation requires the llm dependency group")

import httpx

from opinionlab import schemas, storage
from opinionlab.llm.__main__ import run
from opinionlab.llm.budget import BudgetExceeded, OpenAIBudget
from opinionlab.llm.continuation import resume
from opinionlab.llm.schemas import Message, OpenAIRuntime
from opinionlab.llm.simulation import ExchangeFailed


class BudgetContinuationTests(unittest.TestCase):
    scenario = Path("scenarios/llm-smoke.json")

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.requests = []
        self.revision = "sol-snapshot"
        self.invalid_at = None
        self.rate_limited_at = None
        self.client = self.enterContext(httpx.Client(base_url="https://api.openai.com",
            transport=httpx.MockTransport(self.respond)))

    def respond(self, request):
        payload = json.loads(request.content)
        prompt = payload["messages"][0]["content"]
        self.requests.append(prompt)
        if len(self.requests) == self.rate_limited_at:
            return httpx.Response(429, json={"error": {"code": "resource_unavailable"}})
        opinion = {"position": "support", "strength": 1}
        if payload["response_format"]["json_schema"]["name"] == "ScoredReply":
            opinion = {"score": None if "Anna" in prompt else 0.56}
        for line in prompt.splitlines():
            if line.startswith("Aktualne stanowisko: "):
                opinion = json.loads(line.removeprefix("Aktualne stanowisko: "))
        content = json.dumps({"text": storage.prompt_hash(prompt)[:20], "opinion": opinion})
        if len(self.requests) == self.invalid_at:
            content = "{}"
        return httpx.Response(200, json={
            "id": "test", "model": self.revision,
            "service_tier": payload["service_tier"],
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 500, "completion_tokens": 40,
                      "prompt_tokens_details": {"cache_write_tokens": 0, "cached_tokens": 0}},
        })

    def start(self, name, limit, window=None, model="gpt-6.2-sol", cache_fallback_at=None, **options):
        folder = self.root / name
        args = SimpleNamespace(scenario=self.scenario, runs=folder, prompts=Path("prompts/llm"),
                               repetition=0, reasoning_effort="low", budget_usd=limit, stop_after_unchanged=window,
                               budget_ledger=folder / "budget.sqlite", **options)
        # Reproduce the original runner's full-window reservation at a mid-sweep stop.
        original = OpenAIBudget.reserve
        def reserve(budget, tokens, *args):
            try:
                return original(budget, tokens, *args)
            except BudgetExceeded as exc:
                if len(self.requests) == cache_fallback_at:
                    raise
                raise RuntimeError(str(exc)) from exc

        with patch.object(OpenAIBudget, "reserve", reserve):
            if limit != "10":
                with self.assertRaisesRegex(RuntimeError, "budget limit"):
                    run(args, self.client, OpenAIRuntime(model_id=model))
            else:
                run(args, self.client, OpenAIRuntime(model_id=model))
        return next(folder.glob("*/manifest.json")).parent

    def test_flex_continuation_preserves_tier_and_replays_uncached_request(self):
        self.rate_limited_at = 3
        stopped = self.start("flex", "0.23156", model="gpt-6-luna", service_tier="flex", cache_fallback_at=10)
        original = storage.read_jsonl(stopped / "attempts.jsonl", schemas.LLMCall)
        self.assertEqual(original[-2].request.get("prompt_cache_options"), {"mode": "explicit"})
        result = self.root / "continued"
        resume(stopped, result, self.scenario, self.client)
        calls = storage.read_jsonl(result / "attempts.jsonl", schemas.LLMCall)
        self.assertTrue(all(call.request["service_tier"] == "flex" for call in calls))
        self.assertEqual(len(self.requests), 23)  # 22 paid responses and one capacity rejection
        provenance = json.loads((result / "continuation.json").read_text())
        self.assertEqual(Decimal(provenance["total_accounted_usd"]), Decimal("0.00077"))

    def test_preserves_prefix_and_only_pays_for_remaining_listener_and_contacts(self):
        full = self.start("full", "10")
        expected = self.requests.copy()
        self.requests.clear()
        stopped = self.start("stopped", "4.637")
        self.assertEqual(len(self.requests), 9)  # includes the speaker of event 4
        original = {p.name: p.read_bytes() for p in stopped.iterdir()}
        result = self.root / "continued"
        resume(stopped, result, self.scenario, self.client)
        self.assertEqual(self.requests, expected)
        self.assertEqual(original, {p.name: p.read_bytes() for p in stopped.iterdir()})
        for name, model in (("messages.jsonl", Message), ("events.jsonl", schemas.InteractionResult),
                            ("updates.jsonl", schemas.AgentUpdate)):
            self.assertEqual([r.model_dump(exclude={"run_id"}) for r in storage.read_jsonl(full / name, model)],
                             [r.model_dump(exclude={"run_id"}) for r in storage.read_jsonl(result / name, model)])
        self.assertTrue((result / "attempts.jsonl").read_bytes().startswith(original["attempts.jsonl"]))
        attempts = storage.read_jsonl(result / "attempts.jsonl", schemas.LLMCall)
        self.assertEqual(len({r.call_id for r in attempts}), len(attempts))
        cost = json.loads((result / "cost.json").read_text())
        self.assertEqual((cost["attempt_count"], cost["failed_attempts"], cost["output_tokens"]), (23, 1, 880))
        origin = json.loads((result / "continuation.json").read_text())
        self.assertEqual(origin["original_manifest"], json.loads(original["manifest.json"]))
        self.assertEqual(origin["failed_event"], json.loads(original["failed_event.json"]))
        self.assertEqual(Decimal(origin["total_accounted_usd"]), Decimal("0.0308"))
        self.assertEqual(Decimal(origin["segment_accounted_usd"]), Decimal("0.0182"))
        # A second execution cannot consume the already continued tail.
        with self.assertRaisesRegex(ValueError, "ledger"):
            resume(stopped, self.root / "duplicate", self.scenario, self.client)
        self.assertEqual(self.requests, expected)

    def test_invalid_frozen_artifacts_fail_before_any_new_call(self):
        stopped = self.start("stopped", "4.637")
        path = stopped / "events.jsonl"
        path.write_bytes(path.read_bytes().replace(b'"event_id":1', b'"event_id":100', 1))
        count = len(self.requests)
        with self.assertRaisesRegex((ValueError, ExchangeFailed), "prefix"):
            resume(stopped, self.root / "invalid", self.scenario, self.client)
        self.assertEqual(len(self.requests), count)

    def test_blind_budget_stops_replay_the_same_initial_answers(self):
        full = self.start("full", "10", blind_start=True)
        expected = self.requests.copy()
        for limit, diagnostic in (("4.629", "failed_initial"), ("4.637", "failed_event")):
            with self.subTest(diagnostic):
                self.requests.clear()
                stopped = self.start(limit, limit, blind_start=True)
                self.assertTrue((stopped / f"{diagnostic}.json").exists())
                result = self.root / diagnostic
                resume(stopped, result, self.scenario, self.client)
                self.assertEqual(self.requests, expected)
                for name, model in (("messages.jsonl", Message), ("events.jsonl", schemas.InteractionResult)):
                    self.assertEqual([r.model_dump(exclude={"run_id"}) for r in storage.read_jsonl(full / name, model)],
                                     [r.model_dump(exclude={"run_id"}) for r in storage.read_jsonl(result / name, model)])

    def test_revision_change_aborts_without_committing_the_changed_reply(self):
        stopped = self.start("stopped", "4.637")
        self.revision = "different-snapshot"
        result = self.root / "changed"
        with self.assertRaisesRegex(ExchangeFailed, "revision"):
            resume(stopped, result, self.scenario, self.client)
        self.assertEqual((result / "events.jsonl").read_bytes(), (stopped / "events.jsonl").read_bytes())
        self.assertEqual(json.loads((result / "manifest.json").read_text())["status"], "failed")

    def test_paid_structured_retry_is_replayed_without_resending_it(self):
        self.invalid_at = 4
        self.start("full", "10", window=8)
        expected = self.requests.copy()
        self.requests.clear()
        stopped = self.start("stopped", "4.637", window=8)
        result = self.root / "continued"
        resume(stopped, result, self.scenario, self.client)
        self.assertEqual(self.requests, expected)
        manifest = storage.read_json(result / "manifest.json", schemas.RunManifest)
        self.assertEqual(manifest.stopped_after_sweep, 4)
        cost = json.loads((result / "cost.json").read_text())
        self.assertEqual((cost["attempt_count"], cost["failed_attempts"], cost["retries"]), (20, 2, 1))
