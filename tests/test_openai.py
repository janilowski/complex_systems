import json
import sqlite3
from contextlib import closing
import sys
import tarfile
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

if any(find_spec(name) is None for name in ("httpx", "langchain", "langchain_core", "langsmith")):
    raise unittest.SkipTest("OpenAI provider tests require the llm dependency group")

import httpx

from opinionlab import schemas, storage
from opinionlab.analysis.__main__ import analyze
from opinionlab.llm import __main__ as cli
from opinionlab.llm.backend import ActionError, LlamaChat, OpenAIChat, generate
from opinionlab.llm.budget import OpenAIBudget


class OpenAICLITests(unittest.TestCase):
    def setUp(self):
        self.runs = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.requests = []

    def run_cli(self, handler, *args, model="gpt-6.2-sol", scenario="scenarios/llm-smoke.json"):
        argv = ["opinionlab.llm", "openai", str(scenario), "--model", model,
                "--runs", str(self.runs), *args]
        client = httpx.Client(base_url="https://api.openai.com", transport=httpx.MockTransport(handler))
        with patch.object(sys, "argv", argv), patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}), \
                patch.object(cli.httpx, "Client", return_value=client) as factory:
            cli.main()
        self.assertEqual(factory.call_args.kwargs["headers"]["Authorization"], "Bearer test-key")

    def reply(self, request):
        self.assertEqual(str(request.url), "https://api.openai.com/v1/chat/completions")
        payload = json.loads(request.content)
        self.requests.append(payload)
        prompt = payload["messages"][0]["content"]
        state = {"position": "support", "strength": 1}
        for line in prompt.splitlines():
            if line.startswith("Aktualne stanowisko: "):
                state = json.loads(line.removeprefix("Aktualne stanowisko: "))
        return httpx.Response(200, json={
            "id": "chatcmpl-test", "model": "served-snapshot",
            "choices": [{"message": {"content": json.dumps({"text": "Tak.", "opinion": state})},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 500, "completion_tokens": 40},
        })

    def test_completed_run_uses_only_hosted_options_and_records_usage(self):
        self.run_cli(self.reply, "--reasoning-effort", "low")
        self.assertEqual(len(self.requests), 22)
        for payload in self.requests:
            self.assertEqual(payload["reasoning_effort"], "low")
            schema = payload["response_format"]["json_schema"]
            self.assertTrue(schema["strict"])
            self.assertNotIn("minLength", schema["schema"]["properties"]["text"])
            self.assertTrue({"temperature", "top_p", "seed", "timings_per_token"}.isdisjoint(payload))
        directory, = self.runs.iterdir()
        manifest = storage.read_json(directory / "manifest.json", schemas.RunManifest)
        self.assertEqual(manifest.status, "completed")
        self.assertEqual(manifest.provider, "openai")
        self.assertFalse(manifest.llm_seed_supported)
        attempts = storage.read_jsonl(directory / "attempts.jsonl", schemas.LLMCall)
        self.assertTrue(all(call.seed_requested is None and call.temperature is None for call in attempts))
        cost = json.loads((directory / "cost.json").read_text())
        self.assertEqual(cost["output_tokens"], 880)
        self.assertTrue(cost["token_counts_complete"])
        self.assertTrue(all(call.model_revision == "served-snapshot" for call in attempts))
        summary = analyze(directory, directory / "metrics.csv")
        self.assertEqual(summary["run_id"], manifest.run_id)

    def test_archived_standard_tier_preserves_the_model_hash(self):
        self.run_cli(self.reply)
        directory, = self.runs.iterdir()
        model = json.loads((directory / "manifest.json").read_text())["model"]
        self.assertNotIn("unique_sentences", model["parameters"])
        self.assertNotIn("service_tier", model["parameters"])
        for extra in ({}, {"service_tier": "default", "unique_sentences": True}):
            model["parameters"].update(extra)
            parsed = schemas.ModelConfig.model_validate(model)
            self.assertEqual(storage.content_hash(parsed.model_dump()), storage.content_hash(model))

    def test_output_limit_is_recorded_and_sent(self):
        self.run_cli(self.reply, "--max-output-tokens", "102400")
        directory, = self.runs.iterdir()
        manifest = storage.read_json(directory / "manifest.json", schemas.RunManifest)
        self.assertEqual(manifest.model.parameters["max_output_tokens"], 102400)
        self.assertTrue(all(request["max_completion_tokens"] == 102400 for request in self.requests))

    def test_parallel_run_preserves_prompts_history_and_stopping_point(self):
        options = ("--stop-after-unchanged", "8")
        self.run_cli(self.reply, *options)
        serial, = self.runs.iterdir()

        def attempts(directory):
            return {call.call_id: call for call in storage.read_jsonl(directory / "attempts.jsonl", schemas.LLMCall)}

        baseline = attempts(serial)
        simultaneous = {baseline[f"{event}-speaker-1"].prompt_text for event in (1, 2)}
        barrier = Barrier(2, timeout=5)

        def respond(request):
            if json.loads(request.content)["messages"][0]["content"] in simultaneous:
                barrier.wait()
            return self.reply(request)

        self.run_cli(respond, *options, "--workers", "4")
        parallel, = set(self.runs.iterdir()) - {serial}
        self.assertEqual(json.loads((parallel / "runtime.json").read_text())["workers"], 4)
        actual = attempts(parallel)
        self.assertEqual(actual.keys(), baseline.keys())
        for key, call in actual.items():
            self.assertEqual((call.request, call.prompt_text), (baseline[key].request, baseline[key].prompt_text))
        for name in ("messages.jsonl", "events.jsonl", "snapshots.csv", "updates.jsonl", "trajectory.csv"):
            self.assertEqual((parallel / name).read_text().replace(parallel.name, serial.name),
                             (serial / name).read_text())
        self.assertEqual(json.loads((parallel / "manifest.json").read_text())["stopped_after_sweep"], 4)

    def test_parallel_failure_accounts_for_uncommitted_conversation(self):
        self.run_cli(self.reply)
        serial, = self.runs.iterdir()
        baseline = storage.read_jsonl(serial / "attempts.jsonl", schemas.LLMCall)
        first = next(call.prompt_text for call in baseline if call.call_id == "1-speaker-1")

        def respond(request):
            if json.loads(request.content)["messages"][0]["content"] == first:
                return httpx.Response(401)
            return self.reply(request)

        with self.assertRaises(SystemExit):
            self.run_cli(respond, "--workers", "2")
        parallel, = set(self.runs.iterdir()) - {serial}
        self.assertEqual((parallel / "events.jsonl").read_text(), "")
        self.assertEqual((parallel / "messages.jsonl").read_text(), "")
        self.assertEqual(json.loads((parallel / "failed_event.json").read_text())["event_id"], 1)
        calls = storage.read_jsonl(parallel / "attempts.jsonl", schemas.LLMCall)
        self.assertEqual({call.call_id for call in calls if call.event_id > 0},
                         {"1-speaker-1", "2-speaker-1", "2-listener-1"})
        cost = json.loads((parallel / "cost.json").read_text())
        self.assertEqual((cost["attempt_count"], cost["output_tokens"]), (5, 160))

    def test_unique_sentences_follow_each_agent_across_roles(self):
        first = "Cenię pracę w skupieniu."
        texts = {
            3: first, 4: first,  # Different agents may use the same sentence.
            8: "CENIĘ PRACĘ W SKUPIENIU! Chcę to podkreślić.",
            9: "Ważny jest też krótki dojazd.",
            10: "Ważny jest też krótki dojazd?",
            12: "Mam wybór. MAM WYBÓR!",
        }

        def respond(request):
            body = self.reply(request).json()
            index = len(self.requests)
            message = body["choices"][0]["message"]
            state = json.loads(message["content"])
            state["text"] = texts.get(index, f"To moja uwaga numer {index}.")
            message["content"] = json.dumps(state)
            return httpx.Response(200, json=body)

        self.run_cli(respond, "--unique-sentences")
        directory, = self.runs.iterdir()
        calls = storage.read_jsonl(directory / "attempts.jsonl", schemas.LLMCall)
        failed = [(c.event_id, c.agent_id, c.call_purpose, c.error) for c in calls if c.status == "failed"]
        self.assertEqual(failed, [(3, 4, "listener", "repeated_sentence"),
                                  (4, 4, "speaker", "repeated_sentence"),
                                  (4, 0, "listener", "repeated_sentence")])
        messages = storage.read_jsonl(directory / "messages.jsonl", schemas.LLMMessage)
        self.assertEqual([m.text for m in messages[:2]], [first, first])
        self.assertEqual(len(messages), 20)
        self.assertEqual(len(calls), 25)

    def test_reasoning_effort_is_optional_for_other_models(self):
        self.run_cli(self.reply, model="another-chat-model")
        self.assertEqual(self.requests[0]["model"], "another-chat-model")
        self.assertNotIn("reasoning_effort", self.requests[0])

    def test_blind_start_ignores_survey_answers_and_rebuilds_exact_scores(self):
        scores = [None, 0, 0.56, -0.02, 0.7]
        def respond(request):
            response = self.reply(request)
            index = len(self.requests) - 1
            if index < 2:
                return response  # Protocol probes
            reply = response.json()
            message = reply["choices"][0]["message"]
            state = json.loads(message["content"])["opinion"]
            score = scores[index - 2] if index < 7 else state["score"]
            if index == 8:  # First listener slightly revises their score.
                score = -0.03
            if index == 10:  # Second listener moves from undecided to neutral.
                score = 0
            message["content"] = json.dumps({"text": "Moja odpowiedź.", "opinion": {"score": score}})
            return httpx.Response(200, json=reply)

        self.run_cli(respond, "--blind-start")
        directory, = self.runs.iterdir()
        original_requests = self.requests.copy()
        attempts = storage.read_jsonl(directory / "attempts.jsonl", schemas.LLMCall)
        self.assertEqual([(a.agent_id, a.call_purpose) for a in attempts[2:7]],
                         [(agent, "initial") for agent in range(5)])
        self.assertEqual(len({a.call_id for a in attempts}), len(attempts))
        rows = storage.read_csv(directory / "snapshots.csv", schemas.OpinionSnapshot)
        self.assertEqual([r.opinion_norm for r in rows if r.sweep == 0], scores)
        self.assertEqual([r.opinion_bin for r in rows[:2]], [None, 0])
        self.assertEqual((rows[5].opinion_norm, rows[5].opinion_changes_total), (0, 1))
        self.assertEqual(rows[8].opinion_norm, -0.03)
        with patch.object(sys, "argv", ["opinionlab.llm", "rebuild", str(directory), str(directory / "rebuilt")]):
            cli.main()
        for name in ("snapshots.csv", "trajectory.csv", "updates.jsonl"):
            self.assertEqual((directory / name).read_bytes(), (directory / "rebuilt" / name).read_bytes())

        # Removing the human answers must leave every request to the model identical.
        scenario = storage.read_json(directory / "scenario.json", schemas.Scenario)
        for agent in scenario.agents:
            agent.initial_opinion = agent.initial_bin = agent.initial_norm = agent.initial_raw = None
            agent.survey_answer = "Trudno powiedzieć."
        scenario.scenario_id = storage.scenario_hash(scenario)
        path = self.runs / "profiles.json"
        storage.write_json(path, scenario)
        self.requests.clear()
        self.run_cli(respond, "--blind-start", scenario=path)
        self.assertEqual(self.requests, original_requests)

    def test_quiet_run_finishes_at_sweep_boundary_and_rebuilds(self):
        self.run_cli(self.reply, "--stop-after-unchanged", "8", "--reasoning-effort", "medium")
        directory, = self.runs.iterdir()
        manifest = storage.read_json(directory / "manifest.json", schemas.RunManifest)
        self.assertEqual((manifest.status, manifest.stopped_after_sweep), ("completed", 4))
        self.assertEqual(manifest.model.parameters["stop_after_unchanged"], 8)
        self.assertEqual(len(self.requests), 2 + 2 * 8)
        self.assertTrue(all("stop_after_unchanged" not in request for request in self.requests))
        summary = analyze(directory, directory / "metrics.csv")
        self.assertEqual(summary["stopped_after_sweep"], 4)
        with patch.object(sys, "argv", ["opinionlab.llm", "rebuild", str(directory), str(directory / "rebuilt")]):
            cli.main()
        for name in ("snapshots.csv", "trajectory.csv", "updates.jsonl"):
            self.assertEqual((directory / name).read_bytes(), (directory / "rebuilt" / name).read_bytes())

        scenario = storage.read_json(directory / "scenario.json", schemas.Scenario)
        path = directory / "manifest.json"
        storage.write_json_atomic(path, manifest.model_copy(update={"status": "running", "finished_at": None,
                                                                   "stopped_after_sweep": None}))
        events = (directory / "events.jsonl").read_text().splitlines(keepends=True)
        (directory / "events.jsonl").write_text("".join(events[:-1]))
        with self.assertRaisesRegex(ValueError, "scheduled events"):
            storage.update_manifest(path, manifest, scenario)
        # A complete prefix can still contain a changed opinion.
        last = json.loads(events[-1])
        last["target_pre_norm"] = 0.5
        (directory / "events.jsonl").write_text("".join(events[:-1]) + json.dumps(last) + "\n")
        with self.assertRaisesRegex(ValueError, "unchanged"):
            storage.update_manifest(path, manifest, scenario)

    def test_exhausted_quota_fails_without_retrying_or_logging_secrets(self):
        def deny(request):
            self.requests.append(request)
            return httpx.Response(429, json={"error": {"code": "insufficient_quota", "message": "test-key"}})

        ledger = Path(self.enterContext(tempfile.TemporaryDirectory())) / "budget.sqlite"
        with patch("opinionlab.llm.backend.sleep"), self.assertRaises(SystemExit):
            self.run_cli(deny, "--budget-usd", "5", "--budget-ledger", str(ledger))
        self.assertEqual(len(self.requests), 1)
        directory, = self.runs.iterdir()
        log = (directory / "attempts.jsonl").read_text()
        with closing(sqlite3.connect(ledger)) as db:
            self.assertEqual(db.execute("SELECT state, amount_nusd FROM requests").fetchall(), [("rejected", 0)])
        self.assertIn("insufficient_quota", log)
        self.assertNotIn("test-key", log)

    def test_low_remaining_budget_disables_caching_for_this_request(self):
        ledger = Path(self.enterContext(tempfile.TemporaryDirectory())) / "budget.sqlite"
        self.run_cli(self.reply, "--budget-usd", "4", "--budget-ledger", str(ledger))
        directory, = self.runs.iterdir()
        attempts = storage.read_jsonl(directory / "attempts.jsonl", schemas.LLMCall)
        for actual, call in zip(self.requests, attempts, strict=True):
            self.assertEqual(actual["prompt_cache_options"], {"mode": "explicit"})
            self.assertEqual(call.request, actual)
        with closing(sqlite3.connect(ledger)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*), SUM(amount_nusd) FROM requests").fetchone(),
                             (22, 22 * (500 * 2000 + 40 * 10_000)))

    def test_explicit_breakpoint_prevents_uncached_fallback(self):
        ledger = Path(self.enterContext(tempfile.TemporaryDirectory())) / "budget.sqlite"
        budget = OpenAIBudget(ledger, "gpt-6.2-sol", "4")
        with httpx.Client(transport=httpx.MockTransport(self.reply)) as client:
            chat = OpenAIChat(client=client, model_id=budget.model, budget=budget)
            request = {
                "max_completion_tokens": 1024,
                "messages": [{"role": "user", "content": [{"text": "test", "prompt_cache_breakpoint": {}}]}],
                "response_format": {"json_schema": {"schema": {"properties": {"text": {}}}}},
            }
            with self.assertRaisesRegex(ActionError, "breakpoints"):
                chat._complete(request)
        self.assertEqual(self.requests, [])
        with closing(sqlite3.connect(ledger)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM requests").fetchone(), (0,))

    def test_timeout_keeps_reservation_and_blocks_retry_before_send(self):
        ledger = Path(self.enterContext(tempfile.TemporaryDirectory())) / "budget.sqlite"

        def timeout(request):
            self.requests.append(json.loads(request.content))
            raise httpx.ReadTimeout("timeout", request=request)

        with patch("opinionlab.llm.backend.sleep"), self.assertRaises(SystemExit):
            self.run_cli(timeout, "--budget-usd", "5", "--budget-ledger", str(ledger))
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(self.requests[0]["service_tier"], "default")
        with closing(sqlite3.connect(ledger)) as db:
            self.assertEqual(db.execute("SELECT state, amount_nusd FROM requests").fetchall(),
                             [("reserved", 4_625_360_000)])

    def test_server_authentication_failure_stops_after_one_request(self):
        def deny(request):
            self.requests.append(request)
            return httpx.Response(401, json={"error": {"message": "Incorrect API key: test-key"}})
        with self.assertRaises(SystemExit):
            self.run_cli(deny)
        self.assertEqual(len(self.requests), 1)
        directory, = self.runs.iterdir()
        self.assertNotIn("test-key", (directory / "attempts.jsonl").read_text())


class LlamaCompatibilityTests(unittest.TestCase):
    def test_pilot_probe_matches_archived_request(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with tarfile.open("results/llm-pilot/temp-0.8.tar.gz") as archive:
            attempt = json.loads(archive.extractfile("temp-0.8/attempts.jsonl").readline())
            manifest = schemas.RunManifest.model_validate_json(archive.extractfile("temp-0.8/manifest.json").read())

        def replay(request):
            if request.url.path == "/apply-template":
                return httpx.Response(200, json={"prompt": attempt["rendered_prompt"]})
            if request.url.path == "/tokenize":
                return httpx.Response(200, json={"tokens": [0] * attempt["input_tokens"]})
            self.assertEqual(json.loads(request.content), attempt["request"])
            return httpx.Response(200, text=attempt["raw_response"])

        options = {k: v for k, v in attempt["request"].items()
                   if k not in ("model", "messages", "seed", "response_format")}
        with httpx.Client(base_url="http://127.0.0.1", transport=httpx.MockTransport(replay)) as client:
            chat = LlamaChat(client=client, model_id=attempt["model_id"], context_size=16384, options=options)
            generate(chat, directory, manifest, 0, 0, 0, "speaker", attempt["prompt_text"])
        actual, = storage.read_jsonl(directory / "attempts.jsonl", schemas.LLMCall)
        for field in ("provider", "model_revision", "seed_requested", "response_text", "prompt_tokens_checked"):
            self.assertEqual(getattr(actual, field), attempt[field])
