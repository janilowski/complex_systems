"""Continue one terminal OpenAI budget stop in a fresh directory, on its original ledger."""

import argparse
import filecmp
import json
import os
import platform
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing
from collections import Counter
from decimal import Decimal
from http import HTTPStatus
from itertools import groupby
from pathlib import Path
from uuid import uuid4

import httpx
from langsmith import tracing_context

from opinionlab import schemas, storage
from opinionlab.analysis.review import review_sample

from .__main__ import git_commit, package_versions, save_cost
from .agent import ASSIGNED_PROMPTS, BLIND_PROMPTS, load_prompts, prompt_hashes
from .backend import ActionError, OpenAIChat, generate, probe
from .budget import NANODOLLARS, CacheMode, OpenAIBudget
from .schemas import Message, OpenAIRuntime, RunCost, RunDetails
from .simulation import FailedInitialization, export, now, simulate


class _PinnedChat(OpenAIChat):
    revision: str

    def _complete(self, request):
        response = super()._complete(request)
        if response.get("model") != self.revision:
            raise ActionError("Served model revision changed")
        return response


def _read_attempts(file):
    for line in file:
        if not line.endswith(b"\n"):
            raise ValueError("Incomplete attempt journal")
        yield schemas.LLMCall.model_validate_json(line)


def _original_budget(source, model, diagnostic):
    # The original CLI keeps a per-model ledger next to this run directory.
    match = re.fullmatch(r"(?:RuntimeError|BudgetExceeded): " + re.escape(model) +
                         r" budget limit \$([\d.]+): \$([\d.]+) accounted, "
                         r"\$([\d.]+) needed for next call", diagnostic)
    if not match:
        raise ValueError("The failed event is not a terminal OpenAI budget stop")
    limit, accounted, needed = map(Decimal, match.groups())
    ledger = source.parent / "budget.sqlite"
    with closing(sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("SELECT limit_nusd FROM budgets WHERE model = ?", (model,)).fetchone()
        total, pending = db.execute("SELECT COALESCE(SUM(amount_nusd),0), "
                                    "COUNT(CASE WHEN state='reserved' THEN 1 END) "
                                    "FROM requests WHERE model = ?", (model,)).fetchone()
    if (row != (limit * NANODOLLARS,) or total != accounted * NANODOLLARS
            or pending or accounted + needed <= limit):
        raise ValueError("Original budget and ledger must agree with the recorded stop")
    return OpenAIBudget(ledger, model, limit), total


def resume(source: Path, output: Path, planned_scenario: Path, client: httpx.Client):
    old = storage.read_json(source / "manifest.json", schemas.RunManifest)
    if (old.status != "failed" or not old.finished_at or old.provider != "openai"
            or old.model.model_variant != "openai_cumulative" or old.llm_seed_supported is not False
            or (source / "continuation.json").exists()):
        raise ValueError("An original, terminal failed OpenAI run is required")
    if output.resolve().is_relative_to(source.resolve()):
        raise ValueError("The continuation directory must be outside the original run")

    scenario = storage.read_json(source / "scenario.json", schemas.Scenario)
    if not (scenario == storage.read_json(planned_scenario, schemas.Scenario)
            and storage.scenario_hash(scenario) == scenario.scenario_id == old.scenario_hash == old.scenario_id):
        raise ValueError("Scenario differs from the frozen experiment")
    details = storage.read_json(source / "runtime.json", RunDetails)
    parameters = old.model.parameters
    expected_sampling = {"max_completion_tokens": parameters["max_output_tokens"],
                         "store": False, "service_tier": parameters.get("service_tier") or "default"}
    if parameters.get("reasoning_effort") is not None:
        expected_sampling["reasoning_effort"] = parameters["reasoning_effort"]
    if (not isinstance(details.runtime, OpenAIRuntime) or details.runtime.model_id != old.provider_model
            or old.model_config_hash != storage.content_hash(old.model.model_dump(mode="json"))
            or details.sampling != expected_sampling or old.model.protocol_mode != "matched_exposure"
            or (parameters["memory_type"], parameters["memory_policy"], parameters["include_own_messages"],
                parameters["max_events"]) != ("cumulative", "all_committed_exchanges", True, max(1, len(scenario.schedule)))
            or old.python_version != platform.python_version() or old.package_versions != package_versions()):
        raise ValueError("Original model, sampling or software environment mismatch")
    if (storage.read_csv(source / "graph.csv", schemas.EdgeSpec) != scenario.edges
            or storage.read_csv(source / "schedule.csv", schemas.ExposureSpec) != scenario.schedule
            or details.graph_hash != storage.content_hash({"edges": [e.model_dump() for e in scenario.edges]})
            or details.schedule_hash != storage.content_hash({"schedule": [e.model_dump() for e in scenario.schedule]})):
        raise ValueError("Original graph or schedule mismatch")
    blind_start = parameters.get("blind_start", False)
    prompts = load_prompts(Path("prompts/llm"), BLIND_PROMPTS if blind_start else ASSIGNED_PROMPTS)
    if (prompt_hashes(prompts) != old.prompt_hashes or any(
            (source / f"prompt-{name}.txt").read_text(encoding="utf-8") != text for name, text in prompts.items())):
        raise ValueError("Original prompts differ")

    if (source / "failed_initial.json").exists():
        if not blind_start or (source / "failed_event.json").exists():
            raise ValueError("Unexpected failed initial answer")
        failure = storage.read_json(source / "failed_initial.json", FailedInitialization)
        failed_key = (-failure.agent_id - 1, failure.agent_id, "initial")
        diagnostic = "failed_initial"
    else:
        failure = storage.read_json(source / "failed_event.json", schemas.InteractionResult)
        planned = next((e for e in scenario.schedule if e.event_id == failure.event_id), None)
        if (planned is None or (failure.run_id, failure.scenario_id, failure.status) != (old.run_id, old.scenario_id, "failed")
                or (failure.sweep, failure.source, failure.target) != (planned.sweep, planned.source, planned.target)):
            raise ValueError("Unexpected failed event")
        failed_key = (failure.event_id, failure.target, "listener") if failure.exposure_delivered else (
            failure.event_id, failure.source, "speaker")
        diagnostic = "failed_event"
    budget, original_charge = _original_budget(source, old.provider_model, failure.error_code)
    parent_cost = storage.read_json(source / "cost.json", RunCost)
    manifest = old.model_copy(update={"status": "running", "finished_at": None})
    output.mkdir(parents=True)
    segment = output / "segment"
    segment.mkdir()
    for name in ("scenario.json", "runtime.json", "graph.csv", "schedule.csv", "attempts.jsonl",
                 *(f"prompt-{name}.txt" for name in prompts)):
        shutil.copyfile(source / name, output / name)
    for name in ("messages", "events"):
        storage.write_jsonl(output / f"{name}.jsonl", [])
    storage.write_jsonl(segment / "attempts.jsonl", [])
    storage.write_json(output / "manifest.json", manifest)
    code = Path(__file__).parents[1]
    provenance = {
        "execution_id": uuid4().hex, "started_at": now(), "git_commit": git_commit(),
        "original_manifest": old.model_dump(mode="json"), "original_cost": parent_cost.model_dump(mode="json"),
        diagnostic: failure.model_dump(mode="json"), "original_source_hash": details.source_hash,
        "original_accounted_usd": str(Decimal(original_charge) / NANODOLLARS),
        "source_hash": storage.content_hash({str(p.relative_to(code)): storage.prompt_hash(p.read_text())
                                             for p in code.rglob("*.py")}),
    }
    with (output / "continuation.json").open("x", encoding="utf-8") as file:
        json.dump(provenance, file, indent=2)
        file.write("\n")

    # Recreate each accepted exchange with the original simulation. The transport
    # enforces identical requests and only serves previously recorded responses.
    live = None
    revision = None
    status = "failed"
    stopped_after_sweep = None
    try:
        with (output / "attempts.jsonl").open("rb") as file, tempfile.TemporaryDirectory() as temp:
            groups = groupby(_read_attempts(file), key=lambda c: (c.event_id, c.agent_id, c.call_purpose))
            totals = Counter()

            def reply(event_id, agent_id, role, prompt, expected=None):
                nonlocal live, revision
                args = manifest, scenario.seeds.llm, event_id, agent_id, role, prompt, expected
                if live is not None:
                    return generate(live, segment, *args)
                key, records = next(groups, (None, ()))
                if key != (event_id, agent_id, role):
                    raise ValueError("Recorded attempt order differs from simulation")
                calls = list(records)
                for retry, call in enumerate(calls):
                    if ((call.run_id, call.provider, call.model_id, call.retry_count, call.call_id)
                            != (old.run_id, "openai", old.provider_model, retry, f"{event_id}-{role}-{retry + 1}")
                            or call.prompt_hash != storage.prompt_hash(call.prompt_text)
                            or call.request["messages"] != [{"role": "user", "content": call.prompt_text}]):
                        raise ValueError("Original attempt identity or prompt differs")
                    totals.update(attempts=1, retries=int(retry > 0), failures=int(call.status == "failed"),
                                  inputs=call.input_tokens or 0, outputs=call.output_tokens or 0)
                recorded = iter(calls)
                last = calls[-1]
                stop = last.status == "failed" and last.error == failure.error_code

                def recorded_response(request):
                    nonlocal revision
                    call = next(recorded)
                    payload = json.loads(request.content)
                    # The original ledger could disable caching on an individual request.
                    cache_options = call.request.get("prompt_cache_options")
                    if not (stop and call is last) and cache_options == {"mode": CacheMode.DISABLED.value}:
                        payload["prompt_cache_options"] = cache_options
                    if payload != call.request:
                        raise ActionError("Recorded request differs from the simulated prompt or settings")
                    if stop and call is last:
                        raise ActionError("Verified original budget stop")
                    if (payload["service_tier"] == "flex" and call.http_status == HTTPStatus.TOO_MANY_REQUESTS
                            and call.status == "failed" and not call.raw_response and call.input_tokens is None
                            and call.output_tokens is None and call is not last):
                        return httpx.Response(HTTPStatus.TOO_MANY_REQUESTS)
                    data = json.loads(call.raw_response)
                    if (not data.get("model") or call.model_revision != data["model"]
                            or (revision is not None and revision != data["model"])):
                        raise ActionError("Inconsistent original model revision")
                    revision = data["model"]
                    if call.response_text != (data["choices"][0]["message"].get("content") or ""):
                        raise ActionError("Original reply differs from its provider response")
                    usage = data.get("usage") or {}
                    cache_usage = usage.get("prompt_tokens_details") or {}
                    if cache_options and (cache_usage.get("cached_tokens") or cache_usage.get("cache_write_tokens")):
                        raise ActionError("Uncached request reported cached tokens")
                    if (call.input_tokens, call.output_tokens) != (usage.get("prompt_tokens"),
                                                                   usage.get("completion_tokens")):
                        raise ActionError("Original usage differs from its provider response")
                    return httpx.Response(200, json=data)

                with httpx.Client(base_url="https://api.openai.com",
                                  transport=httpx.MockTransport(recorded_response)) as replay_client:
                    replay_chat = OpenAIChat(client=replay_client, model_id=old.provider_model,
                                             options=details.sampling)
                    try:
                        accepted = generate(replay_chat, Path(temp), *args)
                    except ActionError as exc:
                        if not stop or str(exc) != "Verified original budget stop":
                            raise
                    else:
                        if stop or last.status != "ok" or next(recorded, None) is not None:
                            raise ValueError("Recorded call outcome differs from offline replay")
                        return accepted

                # The last budget refusal made no request. Resume that exact role,
                # including a previously accepted speaker in the unfinished exchange.
                if (len(calls) != 1 or last.raw_response or last.provider_request_id
                        or last.input_tokens is not None or last.output_tokens is not None
                        or next(groups, None) is not None or not revision or key != failed_key):
                    raise ValueError("Stop differs from the terminal unbilled attempt")
                if (totals["attempts"], totals["retries"], totals["failures"], totals["inputs"], totals["outputs"]
                        ) != (parent_cost.attempt_count, parent_cost.retries, parent_cost.failed_attempts,
                              parent_cost.input_tokens, parent_cost.output_tokens):
                    raise ValueError("Prior cost differs from the attempt journal")
                for name in ("events.jsonl", "messages.jsonl"):
                    if not filecmp.cmp(source / name, output / name, shallow=False):
                        raise ValueError(f"Original committed prefix differs in {name}")
                if isinstance(failure, schemas.InteractionResult):
                    opinions = {agent.agent_id: agent.initial_opinion for agent in scenario.agents}
                    for message in storage.read_jsonl(output / "messages.jsonl", Message):
                        if message.message_type in ("initial", "reaction"):
                            opinions[message.agent_id] = message.opinion
                    speaker, listener = opinions[failure.source], opinions[failure.target]
                    if (failure.source_pre_raw, failure.target_pre_raw, failure.source_pre_norm, failure.target_pre_norm
                            ) != (speaker.raw, listener.raw, speaker.normalized, listener.normalized):
                        raise ValueError("Original failed contact has a different starting opinion")
                # Another worker may have finished replaying the same prefix first.
                with closing(sqlite3.connect(budget.path)) as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    balance, = db.execute("SELECT COALESCE(SUM(amount_nusd),0) FROM requests WHERE model=?",
                                          (budget.model,)).fetchone()
                    if balance != original_charge:
                        raise ValueError("Original ledger balance changed during replay")
                    db.execute("CREATE TABLE IF NOT EXISTS continuations "
                               "(run_id TEXT PRIMARY KEY, execution_id TEXT NOT NULL)")
                    db.execute("INSERT INTO continuations VALUES (?,?)", (old.run_id, provenance["execution_id"]))
                live = _PinnedChat(client=client, model_id=old.provider_model, revision=revision,
                                   options=details.sampling, budget=budget)
                return generate(live, segment, *args)

            with tracing_context(enabled=False):
                probe(reply)
                stopped_after_sweep = simulate(scenario, prompts, output, manifest, reply)
            if live is None:
                raise ValueError("Replay never reached a verified budget stop")
        status = "completed"
    except KeyboardInterrupt:
        status = "interrupted"
        raise
    finally:
        # Preserve the old journal byte-for-byte, including the no-send refusal.
        # The resumed segment has its own attempt IDs and durable per-call log.
        for call in storage.read_jsonl(segment / "attempts.jsonl", schemas.LLMCall):
            storage.append_jsonl(output / "attempts.jsonl", call.model_copy(update={"call_id": "continued-" + call.call_id}))
        finished = manifest.model_copy(update={
            "status": status, "finished_at": now(),
            "stopped_after_sweep": stopped_after_sweep if status == "completed" else None,
        })
        with closing(sqlite3.connect(budget.path)) as db:
            balance, = db.execute("SELECT COALESCE(SUM(amount_nusd),0) FROM requests WHERE model=?",
                                  (budget.model,)).fetchone()
        provenance.update(finished_at=finished.finished_at, status=status,
                          segment_accounted_usd=str(Decimal(balance - original_charge) / NANODOLLARS),
                          total_accounted_usd=str(Decimal(balance) / NANODOLLARS))
        with (output / "continuation.json").open("w", encoding="utf-8") as file:
            json.dump(provenance, file, indent=2)
            file.write("\n")
        messages = export(output, output, scenario, manifest)
        review_sample(output, messages, scenario)
        save_cost(output, finished)
        storage.update_manifest(output / "manifest.json", finished, scenario)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scenario", required=True, type=Path)
    args = parser.parse_args()
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        parser.exit(1, "OPENAI_API_KEY must be set\n")
    with httpx.Client(base_url="https://api.openai.com", headers={"Authorization": f"Bearer {key}"},
                      timeout=httpx.Timeout(180, connect=5), trust_env=False) as client:
        resume(args.source, args.output, args.scenario, client)


if __name__ == "__main__":
    main()
