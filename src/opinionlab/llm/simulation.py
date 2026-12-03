from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from datetime import datetime, timezone
from itertools import groupby

from opinionlab import schemas, storage

from .agent import normalized_sentences, render, survey_question
from .schemas import Message, ScoredTrajectoryRow, TrajectoryRow


class ExchangeFailed(RuntimeError):
    pass


class FailedInitialization(schemas.StrictModel):
    agent_id: schemas.NodeId
    error_code: str


def _independent_batches(schedule, workers):
    for _, sweep in groupby(schedule, key=lambda event: event.sweep):
        batch, participants = [], set()
        for event in sweep:
            agents = (event.source, event.target)
            if len(batch) == workers or participants.intersection(agents):
                yield batch
                batch, participants = [], set()
            batch.append(event)
            participants.update(agents)
        yield batch


def _scheduled_replies(schedule, exchange, workers):
    if workers == 1:
        for event in schedule:
            yield event, exchange(event)
        return

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for batch in _independent_batches(schedule, workers):
            pending = [pool.submit(copy_context().run, exchange, event) for event in batch]
            # Settle every started request before the caller can stop or export costs.
            replies = [future.result() for future in pending]
            yield from zip(batch, replies, strict=True)


def simulate(scenario, prompts, directory, manifest, generate_reply, *, workers=1) -> int | None:
    history = {agent.agent_id: [] for agent in scenario.agents}
    personas = {agent.agent_id: agent.persona_text for agent in scenario.agents}
    initial = {}
    for agent in scenario.agents:
        agent_id = agent.agent_id
        if not manifest.model.parameters.get("blind_start"):
            initial[agent_id] = agent.initial_opinion
            continue
        prompt = survey_question(prompts, scenario.topic, agent.persona_text)
        try:
            answer = generate_reply(-(agent_id + 1), agent_id, "initial", prompt)
        except Exception as exc:
            storage.create_immutable_json(directory / "failed_initial.json",
                                          FailedInitialization(agent_id=agent_id, error_code=str(exc)))
            raise ExchangeFailed(f"Initial answer for agent {agent_id}: {exc}") from exc
        storage.append_jsonl(directory / "messages.jsonl", Message(
            message_id=f"initial-{agent_id}", run_id=manifest.run_id, event_id=0, agent_id=agent_id,
            message_type="initial", text=answer.text, opinion=answer.opinion,
            stance_self_reported=answer.opinion.category,
        ))
        initial[agent_id] = answer.opinion
    current = initial.copy()
    window = manifest.model.parameters.get("stop_after_unchanged")
    recent = deque(maxlen=min(window or 0, len(scenario.schedule)))

    def ask(event, agent_id, role, message=None):
        prompt = render(prompts, scenario.topic, personas[agent_id], initial[agent_id],
                        current[agent_id], history[agent_id], role, message)
        expected = current[agent_id] if role == "speaker" else None
        if manifest.model.parameters.get("unique_sentences"):
            previous = {sentence for exchange in history[agent_id]
                        for sentence in normalized_sentences(exchange.get("wrote") or exchange["replied"])}
            return generate_reply(event.event_id, agent_id, role, prompt, expected, previous_sentences=previous)
        return generate_reply(event.event_id, agent_id, role, prompt, expected)

    def exchange(event):
        statement = None
        try:
            statement = ask(event, event.source, "speaker")
            return statement, ask(event, event.target, "listener", statement.text), None
        except Exception as exc:
            return statement, None, exc

    for event, (statement, reaction, error) in _scheduled_replies(scenario.schedule, exchange, workers):
        source, target = event.source, event.target
        result = dict(
            run_id=manifest.run_id, scenario_id=scenario.scenario_id,
            event_id=event.event_id, sweep=event.sweep, source=source, target=target,
            source_pre_raw=current[source].raw, source_pre_norm=current[source].normalized,
            target_pre_raw=current[target].raw, target_pre_norm=current[target].normalized,
        )
        if error is not None:
            storage.create_immutable_json(directory / "failed_event.json", schemas.InteractionResult(
                **result, exposure_delivered=statement is not None, status="failed", error_code=str(error),
            ))
            raise ExchangeFailed(f"Event {event.event_id}: {error}") from error

        messages = []
        for actor, kind, reply in ((source, "utterance", statement), (target, "reaction", reaction)):
            message = Message(
                message_id=f"{event.event_id}-{kind}", run_id=manifest.run_id,
                event_id=event.event_id, agent_id=actor, message_type=kind, text=reply.text,
                opinion=reply.opinion, stance_self_reported=reply.opinion.category,
            )
            storage.append_jsonl(directory / "messages.jsonl", message)
            messages.append(message)

        # The event commits both messages. Orphaned messages are ignored on replay.
        committed = schemas.InteractionResult(
            **result, exposure_delivered=True, status="ok",
            message_id=messages[0].message_id, response_id=messages[1].message_id,
        )
        storage.append_jsonl(directory / "events.jsonl", committed)
        history[source].append({"event": event.event_id, "wrote": statement.text})
        history[target].append({"event": event.event_id, "read": statement.text,
                                "replied": reaction.text, "opinion": reaction.opinion.model_dump()})
        current[target] = reaction.opinion
        recent.append(committed)
        if (len(recent) == window and event.event_in_sweep + 1 == scenario.exposures_per_sweep
                and event.sweep < scenario.n_sweeps):
            opinions = {agent_id: opinion.normalized for agent_id, opinion in current.items()}
            if schemas.is_stable_window(recent, opinions):
                return event.sweep
    return None


def replay(scenario, manifest, events, messages):
    snapshots, trajectory, updates = [], [], []
    blind = manifest.model.parameters.get("blind_start")
    if blind:
        answers = [m for m in messages if m.message_type == "initial"]
        if ([m.agent_id for m in answers] != [a.agent_id for a in scenario.agents[:len(answers)]]
                or any(m.run_id != manifest.run_id or m.event_id != 0
                       or not isinstance(m.opinion, schemas.ScoredOpinion) for m in answers)):
            raise ValueError("Invalid blind-start answer journal")
        if len(answers) < scenario.n_agents:
            if events or manifest.status == "completed":
                raise ValueError("Missing blind-start answers")
            return snapshots, trajectory, updates
        current = {m.agent_id: m.opinion for m in answers}
    else:
        current = {agent.agent_id: agent.initial_opinion for agent in scenario.agents}
    messages = {message.message_id: message for message in messages}
    row_model = ScoredTrajectoryRow if blind else TrajectoryRow
    counts = dict.fromkeys(current, 0)
    changes = counts.copy()
    last = dict.fromkeys(current)

    def record(sweep, event_id=0, updated=None, *, snapshot=False):
        for agent_id, opinion in sorted(current.items()):
            method = "llm_self_report" if blind or last[agent_id] is not None else "initial_assignment"
            if snapshot:
                snapshots.append(schemas.OpinionSnapshot(
                    run_id=manifest.run_id, scenario_id=scenario.scenario_id, sweep=sweep,
                    agent_id=agent_id, opinion_bin=opinion.category, opinion_raw=opinion.raw,
                    opinion_norm=opinion.normalized, observation_method=method,
                    last_update_event_id=last[agent_id], exposures_received_total=counts[agent_id],
                    updates_applied_total=counts[agent_id], opinion_changes_total=changes[agent_id],
                ))
            else:
                trajectory.append(row_model(
                    run_id=manifest.run_id, scenario_id=scenario.scenario_id, event_id=event_id,
                    sweep=sweep, agent_id=agent_id, **opinion.model_dump(),
                    observation_method=method, updated=agent_id == updated,
                    last_update_event_id=last[agent_id],
                ))

    record(0, snapshot=True)
    record(0)
    by_sweep = {sweep: list(group) for sweep, group in groupby(events, key=lambda event: event.sweep)}
    for sweep in range(1, scenario.n_sweeps + 1):
        batch = by_sweep.get(sweep, [])
        for index, event in enumerate(batch):
            target = event.target
            opinion = messages[event.response_id].opinion
            previous = current[target]
            updates.append(schemas.AgentUpdate(
                update_id=f"{event.event_id}-review", run_id=manifest.run_id,
                scenario_id=scenario.scenario_id, sweep=sweep, update_index=index,
                agent_id=target, trigger_event_ids=[event.event_id], pre_raw=previous.raw,
                pre_norm=previous.normalized, post_raw=opinion.raw, post_norm=opinion.normalized,
                update_rule="llm_self_report",
            ))
            counts[target] += 1
            changes[target] += opinion != current[target]
            current[target] = opinion
            last[target] = event.event_id
            record(sweep, event.event_id, target)
        if len(batch) < scenario.exposures_per_sweep:
            break
        record(sweep, snapshot=True)
    return snapshots, trajectory, updates


def export(directory, output, scenario, manifest, *, recover=False):
    read = storage.recover_jsonl if recover else storage.read_jsonl
    events = read(directory / "events.jsonl", schemas.InteractionResult)
    messages = read(directory / "messages.jsonl", Message)
    snapshots, trajectory, updates = replay(scenario, manifest, events, messages)
    storage.write_csv(output / "snapshots.csv", snapshots, schemas.OpinionSnapshot)
    row_model = ScoredTrajectoryRow if manifest.model.parameters.get("blind_start") else TrajectoryRow
    storage.write_csv(output / "trajectory.csv", trajectory, row_model)
    storage.write_jsonl(output / "updates.jsonl", updates)
    committed = {ref for event in events for ref in (event.message_id, event.response_id)}
    return [message for message in messages if message.message_type == "initial" or message.message_id in committed]


def now():
    return datetime.now(timezone.utc).isoformat()
