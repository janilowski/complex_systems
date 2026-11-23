import json
from pathlib import Path

from opinionlab.storage import prompt_hash


def load_prompts(directory: Path):
    return {name: (directory / f"{name}.txt").read_text(encoding="utf-8")
            for name in ("identity", "speaker", "listener")}


def prompt_hashes(prompts):
    return {name: prompt_hash(text) for name, text in prompts.items()}


def render(prompts, topic, persona, initial, current, history, role, message=None):
    identity = prompts["identity"].format(
        **topic.model_dump(), persona=persona, initial=initial.model_dump_json(),
        current=current.model_dump_json(), history=json.dumps(history, ensure_ascii=False),
    )
    action = prompts[role].format(
        message=json.dumps(message, ensure_ascii=False), persona=persona,
        current=current.model_dump_json(),
    )
    return identity + "\n" + action
