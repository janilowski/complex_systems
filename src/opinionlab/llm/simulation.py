from collections import deque
from datetime import datetime, timezone
from itertools import groupby

from opinionlab import schemas, storage

from .agent import render
from .schemas import Message, TrajectoryRow


class ExchangeFailed(RuntimeError):
    pass


def simulate(scenario, prompts, directory, manifest, generate_reply) -> int | None:
    initial = {agent.agent_id: agent.initial_opinion for agent in scenario.agents}
    current = initial.copy()
    history = {agent.agent_id: [] for agent in scenario.agents}
    personas = {agent.agent_id: agent.persona_text for agent in scenario.agents}
    window = manifest.model.parameters.get("stop_after_unchanged")
    recent = deque(maxlen=min(window or 0, len(scenario.schedule)))

    def ask(event, agent_id, role, message=None):
        prompt = render(prompts, scenario.topic, personas[agent_id], initial[agent_id],
                        current[agent_id], history[agent_id], role, message)
        expected = current[agent_id] if role == "speaker" else None
        return generate_reply(event.event_id, agent_id, role, prompt, expected)

    for event in scenario.schedule:
        source, target = event.source, event.target
        result = dict(
            run_id=manifest.run_id, scenario_id=scenario.scenario_id,
            event_id=event.event_id, sweep=event.sweep, source=source, target=target,
            source_pre_raw=current[source].category, source_pre_norm=current[source].category / 2,
            target_pre_raw=current[target].category, target_pre_norm=current[target].category / 2,
        )
        statement = None
        try:
            statement = ask(event, source, "speaker")
            reaction = ask(event, target, "listener", statement.text)
        except Exception as exc:
            storage.create_immutable_json(directory / "failed_event.json", schemas.InteractionResult(
                **result, exposure_delivered=statement is not None, status="failed", error_code=str(exc),
            ))
            raise ExchangeFailed(f"Event {event.event_id}: {exc}") from exc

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
            opinions = {agent_id: opinion.category / 2 for agent_id, opinion in current.items()}
            if schemas.is_stable_window(recent, opinions):
                return event.sweep
    return None


def replay(scenario, manifest, events, messages):
    snapshots, trajectory, updates = [], [], []
    messages = {message.message_id: message for message in messages}
    current = {agent.agent_id: agent.initial_opinion for agent in scenario.agents}
    counts = dict.fromkeys(current, 0)
    changes = counts.copy()
    last = dict.fromkeys(current)

    def record(sweep, event_id=0, updated=None, *, snapshot=False):
        for agent_id, opinion in sorted(current.items()):
            method = "initial_assignment" if last[agent_id] is None else "llm_self_report"
            if snapshot:
                snapshots.append(schemas.OpinionSnapshot(
                    run_id=manifest.run_id, scenario_id=scenario.scenario_id, sweep=sweep,
                    agent_id=agent_id, opinion_bin=opinion.category, opinion_raw=opinion.category,
                    opinion_norm=opinion.category / 2, observation_method=method,
                    last_update_event_id=last[agent_id], exposures_received_total=counts[agent_id],
                    updates_applied_total=counts[agent_id], opinion_changes_total=changes[agent_id],
                ))
            else:
                trajectory.append(TrajectoryRow(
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
            previous = current[target].category
            updates.append(schemas.AgentUpdate(
                update_id=f"{event.event_id}-review", run_id=manifest.run_id,
                scenario_id=scenario.scenario_id, sweep=sweep, update_index=index,
                agent_id=target, trigger_event_ids=[event.event_id], pre_raw=previous,
                pre_norm=previous / 2, post_raw=opinion.category, post_norm=opinion.category / 2,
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
    storage.write_csv(output / "trajectory.csv", trajectory, TrajectoryRow)
    storage.write_jsonl(output / "updates.jsonl", updates)
    committed = {ref for event in events for ref in (event.message_id, event.response_id)}
    return [message for message in messages if message.message_id in committed]


def now():
    return datetime.now(timezone.utc).isoformat()
