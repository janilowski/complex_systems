import argparse
import os
import platform
import sqlite3
import subprocess
from datetime import datetime
from decimal import InvalidOperation
from functools import partial
from hashlib import file_digest
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from langsmith import tracing_context

from opinionlab import schemas, storage
from opinionlab.analysis.review import review_sample

from .agent import ASSIGNED_PROMPTS, BLIND_PROMPTS, load_prompts, prompt_hashes
from .backend import LlamaChat, OpenAIChat, generate, probe
from .budget import OpenAIBudget
from .schemas import OpenAIRuntime, RunCost, RunDetails, Runtime
from .server import serve
from .simulation import export, now, simulate


def package_versions():
    versions = {}
    for package in (
        "complex-systems",
        "pydantic",
        "langchain",
        "langchain-core",
        "langgraph",
        "httpx",
    ):
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = "unknown"
    return versions


def git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def save_cost(directory, manifest):
    attempts = storage.read_jsonl(directory / "attempts.jsonl", schemas.LLMCall)

    def total(attribute):
        known = [
            value
            for call in attempts
            if (value := getattr(call, attribute)) is not None
        ]
        return sum(known) if known else None

    storage.write_json(
        directory / "cost.json",
        RunCost(
            wall_seconds=(
                datetime.fromisoformat(manifest.finished_at)
                - datetime.fromisoformat(manifest.started_at)
            ).total_seconds(),
            attempt_count=len(attempts),
            retries=sum(call.retry_count > 0 for call in attempts),
            failed_attempts=sum(call.status == "failed" for call in attempts),
            input_tokens=total("input_tokens"),
            output_tokens=total("output_tokens"),
            token_counts_complete=bool(attempts)
            and all(
                call.input_tokens is not None and call.output_tokens is not None
                for call in attempts
            ),
        ),
    )


def verify_server(client, runtime):
    response = client.get("/props")
    response.raise_for_status()
    props = response.json()
    if (
        props["total_slots"],
        props["default_generation_settings"]["n_ctx"],
        props["build_info"],
        props["model_alias"],
    ) != (
        1,
        runtime.context_size,
        runtime.server_version,
        runtime.model_id,
    ):
        raise ValueError("llama-server settings differ from runtime.json")
    model_path = Path(props["model_path"])
    if model_path.name not in runtime.gguf_sha256:
        raise ValueError("Loaded model filename is missing from runtime.json")
    for filename, expected in runtime.gguf_sha256.items():
        if Path(filename).name != filename:
            raise ValueError("GGUF hashes must be keyed by filename")
        with model_path.with_name(filename).open("rb") as model_file:
            if file_digest(model_file, "sha256").hexdigest() != expected:
                raise ValueError(f"GGUF hash mismatch: {filename}")
    return props


def run(args, client, runtime):
    scenario = storage.read_json(args.scenario, schemas.Scenario)
    if scenario.scenario_id != storage.scenario_hash(scenario):
        print(f"Scenario ID: {scenario.scenario_id}")
        print(f"Expected ID: {storage.scenario_hash(scenario)}")
        raise ValueError("Scenario ID does not match the scenario hash")
    if any(not (agent.persona_text or "").strip() for agent in scenario.agents):
        raise ValueError("Every LLM agent needs persona_text")
    blind_start = getattr(args, "blind_start", False)
    if not blind_start and any(
        agent.initial_opinion is None for agent in scenario.agents
    ):
        raise ValueError(
            "Provide initial_opinion for each agent or select --blind-start"
        )
    prompts = load_prompts(
        args.prompts, BLIND_PROMPTS if blind_start else ASSIGNED_PROMPTS
    )
    hosted = isinstance(runtime, OpenAIRuntime)
    local_details = {}
    if hosted:
        parameters = {"temperature": None, "max_output_tokens": 1024}
        sampling = {
            "max_completion_tokens": parameters["max_output_tokens"],
            "store": False,
        }
        if args.reasoning_effort is not None:
            parameters["reasoning_effort"] = sampling["reasoning_effort"] = (
                args.reasoning_effort
            )
        if (args.budget_usd is None) != (args.budget_ledger is None):
            raise ValueError("Supply both --budget-usd and --budget-ledger")
        budget = None
        if args.budget_ledger is not None:
            budget = OpenAIBudget(args.budget_ledger, runtime.model_id, args.budget_usd)
            sampling["service_tier"] = "default"
        chat = OpenAIChat(
            client=client, model_id=runtime.model_id, options=sampling, budget=budget
        )
        provider, revision, variant = "openai", None, "openai_cumulative"
    else:
        props = verify_server(client, runtime)
        local_details = {
            "server_properties": props,
            "chat_template_hash": storage.prompt_hash(props["chat_template"]),
        }
        parameters = {
            "temperature": args.temperature,
            "top_p": 1.0,
            "max_output_tokens": 192,
        }
        sampling = {
            "temperature": args.temperature,
            "top_p": parameters["top_p"],
            "max_tokens": parameters["max_output_tokens"],
            "stream": False,
            "timings_per_token": True,
        }
        chat = LlamaChat(
            client=client,
            model_id=runtime.model_id,
            context_size=runtime.context_size,
            options=sampling.copy(),
        )
        provider, revision, variant = (
            "llama.cpp",
            runtime.model_revision,
            "llama_cpp_cumulative",
        )

    model = schemas.ModelConfig(
        model_family="llm",
        model_variant=variant,
        protocol_mode="matched_exposure",
        implementation_version="1",
        parameters={
            **parameters,
            "blind_start": blind_start,
            "stop_after_unchanged": args.stop_after_unchanged,
            "memory_type": "cumulative",
            "memory_policy": "all_committed_exchanges",
            "max_events": max(1, len(scenario.schedule)),
            "include_own_messages": True,
            "persona_condition": "distinct",
        },
    )
    run_id = uuid4().hex
    directory = args.runs / run_id
    directory.mkdir(parents=True)
    manifest_path = directory / "manifest.json"
    manifest = schemas.RunManifest(
        schema_version=scenario.schema_version,
        run_id=run_id,
        scenario_id=scenario.scenario_id,
        model=model,
        repetition_id=args.repetition,
        execution_id=uuid4().hex,
        status="running",
        started_at=now(),
        git_commit=git_commit(),
        python_version=platform.python_version(),
        package_versions=package_versions(),
        scenario_hash=storage.scenario_hash(scenario),
        model_config_hash=storage.content_hash(model.model_dump(mode="json")),
        prompt_hashes=prompt_hashes(prompts),
        provider=provider,
        provider_model=runtime.model_id,
        model_revision=revision,
        llm_seed_supported=not hosted,
    )
    storage.write_json(directory / "scenario.json", scenario)
    storage.write_csv(directory / "graph.csv", scenario.edges, schemas.EdgeSpec)
    storage.write_csv(
        directory / "schedule.csv", scenario.schedule, schemas.ExposureSpec
    )
    for name, prompt in prompts.items():
        with (directory / f"prompt-{name}.txt").open("x", encoding="utf-8") as file:
            file.write(prompt)
    source = Path(__file__).parents[1]
    source_hash = storage.content_hash(
        {
            str(path.relative_to(source)): storage.prompt_hash(
                path.read_text(encoding="utf-8")
            )
            for path in source.rglob("*.py")
        }
    )
    storage.write_json(
        directory / "runtime.json",
        RunDetails(
            runtime=runtime,
            **local_details,
            source_hash=source_hash,
            graph_hash=storage.content_hash(
                {"edges": [edge.model_dump() for edge in scenario.edges]}
            ),
            schedule_hash=storage.content_hash(
                {"schedule": [event.model_dump() for event in scenario.schedule]}
            ),
            sampling=sampling,
        ),
    )
    for name in ("events", "messages", "attempts"):
        storage.write_jsonl(directory / f"{name}.jsonl", [])
    storage.create_immutable_json(manifest_path, manifest)
    print(f"Run: {directory}", flush=True)
    generate_reply = partial(generate, chat, directory, manifest, scenario.seeds.llm)
    try:
        try:
            with tracing_context(enabled=False):
                probe(generate_reply)
                stopped_after_sweep = simulate(
                    scenario, prompts, directory, manifest, generate_reply
                )
        finally:
            messages = export(directory, directory, scenario, manifest)
            review_sample(directory, messages, scenario)
        completed = manifest.model_copy(
            update={
                "status": "completed",
                "finished_at": now(),
                "stopped_after_sweep": stopped_after_sweep,
            }
        )
        save_cost(directory, completed)
        storage.update_manifest(manifest_path, completed, scenario)
    except (Exception, KeyboardInterrupt) as exc:
        failed = manifest.model_copy(
            update={
                "status": "interrupted"
                if isinstance(exc, KeyboardInterrupt)
                else "failed",
                "finished_at": now(),
            }
        )
        storage.update_manifest(manifest_path, failed)
        if not (directory / "cost.json").exists():
            save_cost(directory, failed)
        raise


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    execute = commands.add_parser("run")
    hosted = commands.add_parser("openai", help="run a hosted OpenAI simulation")
    for command in (execute, hosted):
        command.add_argument("scenario", type=Path)
        command.add_argument("--prompts", type=Path, default=Path("prompts/llm"))
        command.add_argument("--runs", type=Path, default=Path("runs"))
        command.add_argument("--repetition", type=int, default=0)
        command.add_argument(
            "--blind-start",
            action="store_true",
            help="elicit each agent's own score (hundredths or undecided) before any contact",
        )
        command.add_argument(
            "--stop-after-unchanged",
            type=int,
            metavar="N",
            help="stop after N unchanged exchanges covering all listeners and both opposing directions",
        )
    execute.add_argument("runtime", type=Path)
    execute.add_argument("--temperature", type=float, default=0.0)
    hosted.add_argument(
        "--model", required=True, help="OpenAI model ID supporting structured outputs"
    )
    hosted.add_argument(
        "--reasoning-effort", help="reasoning effort supported by the model, e.g. low"
    )
    hosted.add_argument(
        "--budget-usd",
        help="total USD limit for this model across runs using the ledger",
    )
    hosted.add_argument(
        "--budget-ledger",
        type=Path,
        help="SQLite ledger shared across runs and retries",
    )
    rebuild = commands.add_parser("rebuild")
    rebuild.add_argument("run", type=Path)
    rebuild.add_argument("output", type=Path)
    server = commands.add_parser(
        "serve", help="start llama-server and save its runtime configuration"
    )
    server.add_argument("model", type=Path)
    server.add_argument("template", type=Path)
    server.add_argument(
        "runtime", type=Path, help="runtime JSON file for the run command"
    )
    server.add_argument(
        "--device",
        required=True,
        help="llama.cpp device name, e.g. CUDA0, or none for CPU",
    )
    server.add_argument(
        "--gpu-layers",
        type=int,
        help="limit the number of layers offloaded to the device",
    )
    server.add_argument(
        "--context-size", type=int, help="override the context size from the template"
    )
    server.add_argument(
        "--llama-server",
        default="llama-server",
        help="path to the llama-server executable",
    )
    args = parser.parse_args()
    try:
        if args.command == "rebuild":
            manifest = storage.read_json(
                args.run / "manifest.json", schemas.RunManifest
            )
            scenario = storage.read_json(args.run / "scenario.json", schemas.Scenario)
            args.output.mkdir(parents=True)
            export(
                args.run,
                args.output,
                scenario,
                manifest,
                recover=manifest.status != "completed",
            )
        elif args.command == "serve":
            parser.exit(serve(args))
        elif args.command == "openai":
            runtime = OpenAIRuntime(model_id=args.model)
            key = os.environ.get("OPENAI_API_KEY")
            if not key:
                raise ValueError("OPENAI_API_KEY must be set")
            with httpx.Client(
                base_url="https://api.openai.com",
                headers={"Authorization": f"Bearer {key}"},
                timeout=httpx.Timeout(180, connect=5),
                trust_env=False,
            ) as client:
                run(args, client, runtime)
        else:
            runtime = storage.read_json(args.runtime, Runtime)
            if urlsplit(runtime.server_url).hostname not in ("127.0.0.1", "::1"):
                raise ValueError("llama-server must use a loopback address")
            timeout = httpx.Timeout(
                runtime.response_timeout, connect=runtime.connect_timeout
            )
            with httpx.Client(
                base_url=runtime.server_url, timeout=timeout, trust_env=False
            ) as client:
                run(args, client, runtime)
    except subprocess.CalledProcessError as exc:
        parser.exit(exc.returncode, exc.stdout)
    except (
        RuntimeError,
        ValueError,
        OSError,
        InvalidOperation,
        sqlite3.Error,
        httpx.HTTPError,
    ) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
