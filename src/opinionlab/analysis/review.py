from random import Random

from opinionlab import storage


def review_sample(directory, messages, scenario):
    rng = Random(scenario.seeds.llm)
    initial = {m.agent_id: m.stance_self_reported for m in messages if m.message_type == "initial"}
    if not initial:
        initial = {agent.agent_id: agent.initial_bin for agent in scenario.agents}
    groups = {}
    for message in messages:
        groups.setdefault((message.message_type, initial[message.agent_id]), []).append(message)
    storage.write_jsonl(directory / "review_sample.jsonl",
                        [rng.choice(group) for group in groups.values()])
    with (directory / "review_notes.md").open("x", encoding="utf-8") as notes:
        notes.write("# Ręczna ocena wypowiedzi\n\n"
                    "| ID wypowiedzi | Zgodność kierunku i siły | Uwagi o personie |\n"
                    "| --- | --- | --- |\n")
