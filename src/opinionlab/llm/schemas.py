from typing import Literal

from pydantic import ConfigDict, Field

from opinionlab.schemas import LLMMessage, Opinion, OpinionNorm, ScoredOpinion, StrictModel


class Reply(StrictModel):
    model_config = ConfigDict(strict=True, str_strip_whitespace=True)

    text: str = Field(min_length=1)
    opinion: Opinion


class WriteReply(Reply):
    pass


class ReviewReply(Reply):
    pass


class ScoredReply(Reply):
    opinion: ScoredOpinion


class Message(LLMMessage):
    opinion: Opinion | ScoredOpinion


class TrajectoryRow(StrictModel):
    run_id: str
    scenario_id: str
    event_id: int
    sweep: int
    agent_id: int
    position: Literal["oppose", "neutral", "support"]
    strength: int
    observation_method: Literal["initial_assignment", "llm_self_report"]
    updated: bool
    last_update_event_id: int | None


class ScoredTrajectoryRow(StrictModel):
    run_id: str
    scenario_id: str
    event_id: int
    sweep: int
    agent_id: int
    score: OpinionNorm | None
    observation_method: Literal["llm_self_report"]
    updated: bool
    last_update_event_id: int | None


class Runtime(StrictModel):
    server_url: str = "http://127.0.0.1:8080"
    server_version: str
    launch_command: str
    hardware: str
    backend: str
    model_id: str
    model_revision: str
    parameter_size: str
    quantization: str
    gguf_sha256: dict[str, str] = Field(min_length=1)
    context_size: int = Field(gt=0)
    connect_timeout: float = Field(gt=0)
    response_timeout: float = Field(gt=0)


class OpenAIRuntime(StrictModel):
    model_id: str = Field(min_length=1)


class RunDetails(StrictModel):
    workers: int = Field(default=1, ge=1, exclude_if=lambda value: value == 1)
    runtime: Runtime | OpenAIRuntime
    source_hash: str
    server_properties: dict | None = Field(default=None, exclude_if=lambda value: value is None)
    chat_template_hash: str | None = Field(default=None, exclude_if=lambda value: value is None)
    graph_hash: str
    schedule_hash: str
    sampling: dict


class RunCost(StrictModel):
    wall_seconds: float
    attempt_count: int
    retries: int
    failed_attempts: int
    input_tokens: int | None
    output_tokens: int | None
    token_counts_complete: bool
