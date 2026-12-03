import json
import re
import unicodedata
from pathlib import Path

from opinionlab.storage import prompt_hash


ASSIGNED_PROMPTS = ("identity", "speaker", "listener")
BLIND_PROMPTS = ("survey", "state", "speaker", "listener")


def normalized_sentences(text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text).casefold()
    # Keep common Polish abbreviations and decimal numbers inside the sentence.
    text = re.sub(r"\b(?:m\.in|np|tj|tzn|godz|proc|ok|ul)\.(?=\s+\S)",
                  lambda match: match.group().replace(".", " "), text)
    text = re.sub(r"(?<=\d)\.(?=\d)", ",", text)
    return [" ".join(words) for part in re.split(r"[.!?…\n]+", text)
            if (words := re.findall(r"\w+", part))]


def load_prompts(directory: Path, names=ASSIGNED_PROMPTS):
    return {name: (directory / f"{name}.txt").read_text(encoding="utf-8")
            for name in names}


def prompt_hashes(prompts):
    return {name: prompt_hash(text) for name, text in prompts.items()}


def survey_question(prompts, topic, persona):
    return prompts["survey"].format(statement=topic.statement, language=topic.language, persona=persona,
                                    positive_pole=topic.positive_pole, negative_pole=topic.negative_pole)


def render(prompts, topic, persona, initial, current, history, role, message=None):
    if "survey" in prompts:
        identity = survey_question(prompts, topic, persona)
        identity += "\n" + prompts["state"].format(current=current.model_dump_json(),
                                                 history=json.dumps(history, ensure_ascii=False))
    else:
        identity = prompts["identity"].format(
            **topic.model_dump(), persona=persona, initial=initial.model_dump_json(),
            current=current.model_dump_json(), history=json.dumps(history, ensure_ascii=False),
        )
    action = prompts[role].format(
        message=json.dumps(message, ensure_ascii=False), persona=persona,
        current=current.model_dump_json(),
    )
    return identity + "\n" + action
