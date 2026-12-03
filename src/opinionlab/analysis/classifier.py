"""Classify reactions in a saved LLM run with BART-MNLI."""

import argparse
from pathlib import Path

from opinionlab import storage
from opinionlab.schemas import LLMMessage, OpinionNorm, Scenario, StrictModel

MODEL_ID = "facebook/bart-large-mnli"
MODEL_REVISION = "d7645e127eaf1aefc7862fd59a17a5aa8558b8ce"
CLASSIFIED_STANCES_FILE = "classified_stances.json"


class ClassifiedStance(StrictModel):
    message_id: str
    run_id: str
    event_id: int
    agent_id: int
    stance_classified: OpinionNorm


class ClassifiedStances(StrictModel):
    classifier_id: str
    classifier_version: str
    scores: list[ClassifiedStance]


def classify_run(directory: Path, classifier) -> Path:
    """Score reaction texts and atomically write the run's classification file."""
    scenario = storage.read_json(directory / "scenario.json", Scenario)
    reactions = [
        message
        for message in storage.read_jsonl(directory / "messages.jsonl", LLMMessage)
        if message.message_type == "reaction"
    ]
    if not reactions:
        raise ValueError(f"No reaction messages in {directory / 'messages.jsonl'}")

    statement = scenario.topic.statement
    support = f'The author supports the statement "{statement}".'
    neutral = f'The author is neutral about the statement "{statement}".'
    oppose = f'The author opposes the statement "{statement}".'
    predictions = classifier(
        [reaction.text for reaction in reactions],
        candidate_labels=[support, neutral, oppose],
        hypothesis_template="{}",
        batch_size=8,
    )

    scores = []
    for reaction, prediction in zip(reactions, predictions, strict=True):
        probabilities = dict(
            zip(prediction["labels"], prediction["scores"], strict=True)
        )
        scores.append(
            ClassifiedStance(
                message_id=reaction.message_id,
                run_id=reaction.run_id,
                event_id=reaction.event_id,
                agent_id=reaction.agent_id,
                stance_classified=round(
                    probabilities[support] - probabilities[oppose], 2
                ),
            )
        )

    output = directory / CLASSIFIED_STANCES_FILE
    storage.write_json_atomic(
        output,
        ClassifiedStances(
            classifier_id=MODEL_ID,
            classifier_version=MODEL_REVISION,
            scores=scores,
        ),
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="saved LLM run")
    args = parser.parse_args()

    from transformers import pipeline

    classifier = pipeline(
        "zero-shot-classification",
        model=MODEL_ID,
        revision=MODEL_REVISION,
        model_kwargs={"use_safetensors": True},
    )
    print(classify_run(args.directory, classifier))


if __name__ == "__main__":
    main()
