from bisect import bisect_right
from collections.abc import Collection
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

OpinionBin = Literal[-2, -1, 0, 1, 2]
NodeId = Annotated[int, Field(ge=0)]
ModelFamily = Literal["deffuant", "hk", "baumann", "llm"]
ProtocolMode = Literal["matched_exposure", "native_dynamics"]
OPINION_THRESHOLDS = (-0.75, -0.25, 0.25, 0.75)


def _hundredths(value: float) -> float:
    if round(value, 2) != value:
        raise ValueError("opinion score must have at most two decimal places")
    return value


OpinionNorm = Annotated[float, Field(strict=True, ge=-1, le=1), AfterValidator(_hundredths)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class TopicSpec(StrictModel):
    topic_id: str
    statement: str
    language: str
    topic_type: Literal["factual", "normative"]
    positive_pole: str
    negative_pole: str
    ground_truth: bool | None = None
    framing_id: str


class Seeds(StrictModel):
    network: int
    initialization: int
    interaction: int
    llm: int
    activity: int | None = Field(default=None, exclude_if=lambda value: value is None)
    dynamics: int | None = Field(default=None, exclude_if=lambda value: value is None)


class Opinion(StrictModel):
    model_config = ConfigDict(strict=True)

    position: Literal["oppose", "neutral", "support"]
    strength: int = Field(ge=0, le=2)

    @model_validator(mode="after")
    def check_strength(self) -> Self:
        if (self.position == "neutral") != (self.strength == 0):
            raise ValueError("neutral requires strength 0; other positions require 1 or 2")
        return self

    @property
    def category(self) -> int:
        return -self.strength if self.position == "oppose" else self.strength

    @property
    def normalized(self) -> float:
        return self.category / 2

    @property
    def raw(self) -> int:
        return self.category


class ScoredOpinion(StrictModel):
    score: OpinionNorm | None

    @property
    def category(self) -> int | None:
        return bisect_right(OPINION_THRESHOLDS, self.score) - 2 if self.score is not None else None

    @property
    def normalized(self) -> float | None:
        return self.score

    @property
    def raw(self) -> float | None:
        return self.score


class AgentSpec(StrictModel):
    agent_id: NodeId
    persona_id: str
    persona_text: str | None = Field(default=None, exclude_if=lambda value: value is None)
    survey_answer: str | None = Field(default=None, min_length=1, exclude_if=lambda value: value is None)
    initial_opinion: Opinion | None = Field(default=None, exclude_if=lambda value: value is None)
    initial_bin: OpinionBin | None = Field(default=None, exclude_if=lambda value: value is None)
    initial_norm: float | None = Field(default=None, ge=-1, le=1, exclude_if=lambda value: value is None)
    initial_raw: float | None = None
    block_id: int | None = None

    @model_validator(mode="after")
    def check_opinions(self) -> Self:
        if self.initial_norm != (self.initial_bin / 2 if self.initial_bin is not None else None):
            raise ValueError("initial_norm must equal initial_bin / 2")
        if self.initial_opinion is not None and self.initial_opinion.category != self.initial_bin:
            raise ValueError("initial_opinion must match initial_bin")
        return self


class EdgeSpec(StrictModel):
    source: NodeId
    target: NodeId


class ExposureSpec(EdgeSpec):
    event_id: int = Field(ge=1)
    sweep: int = Field(ge=1)
    event_in_sweep: int = Field(ge=0)


class Scenario(StrictModel):
    schema_version: str
    scenario_id: str
    topic: TopicSpec
    n_agents: int = Field(gt=1)
    n_sweeps: int = Field(gt=0)
    exposures_per_sweep: int = Field(ge=0)
    network_type: Literal["ER", "WS", "SBM"]
    network_params: dict
    initialization_type: str
    interaction_policy: str
    seeds: Seeds
    agents: list[AgentSpec]
    edges: list[EdgeSpec]
    schedule: list[ExposureSpec]

    @model_validator(mode="after")
    def check_structure(self) -> Self:
        if len(self.agents) != self.n_agents:
            raise ValueError("agents count must equal n_agents")
        if {a.agent_id for a in self.agents} != set(range(self.n_agents)):
            raise ValueError("agent IDs must be unique and cover 0..n_agents-1")
        edges = set()
        for edge in self.edges:
            if max(edge.source, edge.target) >= self.n_agents:
                raise ValueError("edge references an unknown agent")
            pair = tuple(sorted((edge.source, edge.target)))
            if edge.source == edge.target or pair in edges:
                raise ValueError("self-loops and duplicate edges are forbidden")
            edges.add(pair)
        ids = [event.event_id for event in self.schedule]
        if len(set(ids)) != len(ids) or ids != sorted(ids):
            raise ValueError("event IDs must be unique and increasing")
        positions = []
        for event in self.schedule:
            if tuple(sorted((event.source, event.target))) not in edges:
                raise ValueError("contact must follow a stored edge")
            positions.append((event.sweep, event.event_in_sweep))
        expected = [
            (sweep, index)
            for sweep in range(1, self.n_sweeps + 1)
            for index in range(self.exposures_per_sweep)
        ]
        if positions != expected:
            raise ValueError("schedule must contain ordered exposures for every sweep")
        return self


class DeffuantParameters(StrictModel):
    epsilon: float = Field(gt=0)
    mu: float = Field(ge=0, le=0.5)


class HKParameters(StrictModel):
    epsilon: float = Field(gt=0)
    update_mode: Literal["synchronous"] = "synchronous"


class BaumannParameters(StrictModel):
    K: float = Field(ge=0)
    alpha: float = Field(ge=0)
    beta: float = Field(ge=0)
    dt: float = Field(gt=0)
    integration_steps: int = Field(gt=0)
    activity: list[Annotated[float, Field(ge=0, le=1)]] | None = None
    m: int | None = Field(default=None, gt=0)
    reciprocity: float | None = Field(default=None, ge=0, le=1)
    distance_floor: float = Field(default=1e-9, gt=0)
    activity_min: float | None = Field(default=None, gt=0, le=1)
    gamma: float | None = Field(default=None, gt=1)


class LLMParameters(StrictModel):
    temperature: float | None = Field(ge=0)
    top_p: float | None = Field(default=None, gt=0, le=1)
    max_output_tokens: int | None = Field(default=None, gt=0)
    reasoning_effort: str | None = Field(default=None, exclude_if=lambda value: value is None)
    service_tier: Literal["default"] | None = Field(default=None, exclude_if=lambda value: value is None)
    frequency_penalty: float | None = None
    memory_type: Literal["cumulative", "reflective"]
    memory_policy: str
    max_events: int = Field(gt=0)
    include_own_messages: bool
    persona_condition: str
    stop_after_unchanged: int | None = Field(default=None, gt=0, strict=True, exclude_if=lambda value: value is None)
    blind_start: bool = Field(default=False, strict=True, exclude_if=lambda value: not value)
    unique_sentences: bool = Field(default=False, strict=True, exclude_if=lambda value: not value)


class ModelConfig(StrictModel):
    model_family: ModelFamily
    model_variant: str
    protocol_mode: ProtocolMode
    parameters: dict
    implementation_version: str

    @model_validator(mode="after")
    def check_parameters(self) -> Self:
        parameter_model = {
            "deffuant": DeffuantParameters,
            "hk": HKParameters,
            "baumann": BaumannParameters,
            "llm": LLMParameters,
        }[self.model_family]
        validated = parameter_model.model_validate(self.parameters)
        self.parameters = validated.model_dump()
        return self


class RunManifest(StrictModel):
    schema_version: str
    run_id: str
    scenario_id: str
    model: ModelConfig
    repetition_id: int = Field(ge=0)
    execution_id: str
    status: Literal["running", "completed", "failed", "interrupted"]
    started_at: str
    finished_at: str | None = None
    git_commit: str
    python_version: str
    package_versions: dict[str, str]
    scenario_hash: str
    model_config_hash: str
    prompt_hashes: dict[str, str]
    provider: str | None = None
    provider_model: str | None = None
    model_revision: str | None = None
    llm_seed_supported: bool | None = None
    stopped_after_sweep: int | None = Field(default=None, gt=0, strict=True, exclude_if=lambda value: value is None)

    def observed_sweeps(self, scenario: Scenario) -> int:
        stop = self.stopped_after_sweep
        if stop is None:
            return scenario.n_sweeps
        window = self.model.parameters.get("stop_after_unchanged")
        if (self.status != "completed" or self.model.model_family != "llm"
                or self.model.protocol_mode != "matched_exposure" or not window
                or not 0 < stop < scenario.n_sweeps or stop * scenario.exposures_per_sweep < window):
            raise ValueError("Invalid early stop for this model, scenario and observation window")
        return stop


class InteractionResult(StrictModel):
    """Wynik pojedynczej próby kontaktu source -> target."""

    run_id: str
    scenario_id: str

    event_id: int = Field(ge=1)
    sweep: int = Field(ge=1)

    source: NodeId
    target: NodeId

    source_pre_norm: OpinionNorm | None
    target_pre_norm: OpinionNorm | None

    source_pre_raw: float | None = None
    target_pre_raw: float | None = None

    exposure_delivered: bool

    # None dla modeli bez bounded confidence.
    confidence_compatible: bool | None = None

    # Referencje do zapisanych wypowiedzi LLM.
    message_id: str | None = None
    response_id: str | None = None

    status: Literal["ok", "skipped", "failed"]
    error_code: str | None = None

    @model_validator(mode="after")
    def check_contact(self) -> Self:
        if self.source == self.target:
            raise ValueError("self-contact is forbidden")

        if self.status == "ok" and not self.exposure_delivered:
            raise ValueError("successful interaction requires delivery")

        if self.status == "skipped" and self.exposure_delivered:
            raise ValueError("skipped interaction cannot be delivered")

        if self.status == "failed" and not self.error_code:
            raise ValueError("failed interaction requires error_code")

        if self.status != "failed" and self.error_code is not None:
            raise ValueError("error_code is only allowed for failure")

        return self


class AgentUpdate(StrictModel):
    """Pojedyncza wykonana aktualizacja stanu agenta."""

    update_type: Literal["single"] = "single"

    update_id: str = Field(min_length=1)
    run_id: str
    scenario_id: str

    sweep: int = Field(ge=1)

    update_index: int = Field(ge=0)

    agent_id: NodeId

    trigger_event_ids: list[Annotated[int, Field(ge=1)]] = Field(default_factory=list)

    pre_raw: float | None = None
    post_raw: float | None = None

    pre_norm: OpinionNorm | None
    post_norm: OpinionNorm | None

    update_rule: str = Field(min_length=1)

    model_time: float | None = Field(default=None, ge=0)
    integration_step: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def check_update(self) -> Self:
        if self.update_rule != "llm_self_report" and (self.pre_raw is None) != (self.post_raw is None):
            raise ValueError("pre_raw and post_raw must both be present or absent")

        if len(self.trigger_event_ids) != len(set(self.trigger_event_ids)):
            raise ValueError("trigger_event_ids contains duplicates")

        if (self.model_time is None) != (self.integration_step is None):
            raise ValueError("model_time and integration_step must be set together")

        return self


class BatchUpdate(AgentUpdate):
    """Aktualizacja agenta ze wspólnego stanu rundy."""

    update_type: Literal["batch"] = "batch"

    batch_id: str = Field(min_length=1)

    reference_sweep: int = Field(ge=0)

    compatible_sources: list[NodeId] = Field(default_factory=list)

    aggregation_policy: Literal[
        "unique_sources",
        "repeated_exposures",
        "all_network_neighbors",
    ] = "unique_sources"

    @model_validator(mode="after")
    def check_batch(self) -> Self:
        if self.reference_sweep != self.sweep - 1:
            raise ValueError("batch must use previous sweep as input")

        if self.agent_id in self.compatible_sources:
            raise ValueError("compatible_sources must exclude the updated agent")

        if len(self.compatible_sources) != len(set(self.compatible_sources)):
            raise ValueError("compatible_sources contains duplicates")

        return self


class OpinionSnapshot(StrictModel):
    run_id: str
    scenario_id: str

    sweep: int = Field(ge=0)
    agent_id: int = Field(ge=0)

    opinion_bin: OpinionBin | None
    opinion_norm: OpinionNorm | None

    opinion_raw: float | None = None

    observation_method: Literal[
        "initial_assignment",
        "classic_quantizer",
        "llm_self_report",
        "frozen_classifier",
    ]

    last_update_event_id: int | None = None

    exposures_received_total: int = Field(ge=0)
    updates_applied_total: int = Field(ge=0)
    opinion_changes_total: int = Field(ge=0)

    @model_validator(mode="after")
    def check_opinion(self) -> Self:
        if self.observation_method == "llm_self_report":
            if self.opinion_bin != ScoredOpinion(score=self.opinion_norm).category:
                raise ValueError("opinion_bin must match the reported score")
        elif self.opinion_bin is None or self.opinion_norm != self.opinion_bin / 2:
            raise ValueError("opinion_norm must equal opinion_bin / 2")
        return self


class LLMMessage(StrictModel):
    message_id: str
    run_id: str
    event_id: int

    agent_id: int
    message_type: Literal["utterance", "reaction", "memory_summary", "initial"]

    text: str
    stance_self_reported: OpinionBin | None = None
    stance_classified: OpinionBin | None = None

    opinion: Opinion | ScoredOpinion | None = Field(default=None, exclude_if=lambda value: value is None)

    classifier_id: str | None = None
    classifier_version: str | None = None


class LLMCall(StrictModel):
    call_id: str
    run_id: str
    event_id: int

    agent_id: int
    call_purpose: Literal["speaker", "listener", "classifier", "memory_update", "initial"]

    provider: str
    model_id: str
    model_revision: str | None = None

    temperature: float | None = Field(ge=0)
    seed_requested: int | None = None

    prompt_text: str
    prompt_hash: str
    response_text: str

    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None

    latency_ms: float | None = None
    retry_count: int = Field(ge=0)

    provider_request_id: str | None = None
    status: Literal["ok", "failed"]

    request: dict | None = None
    rendered_prompt: str | None = None
    prompt_tokens_checked: int | None = None
    raw_response: str | None = None
    finish_reason: str | None = None
    timings: dict | None = None
    error: str | None = None


class MetricRow(StrictModel):
    run_id: str
    scenario_id: str
    sweep: int = Field(ge=0)
    metric_name: str
    metric_value: float | None
    metric_version: str
    scope: Literal["population", "network", "interaction"]
    unit: str
    n_valid_agents: int = Field(ge=0)


def is_stable_window(events: Collection[InteractionResult], opinions: dict[int, float | None]) -> bool:
    if {event.target for event in events} != opinions.keys():
        return False
    # Only listeners update. A change is visible at their next contact or in their final opinion.
    if any(event.status != "ok" or event.target_pre_norm != opinions[event.target]
           or event.source_pre_norm != opinions[event.source] for event in events):
        return False
    known = [value for value in opinions.values() if value is not None]
    if known and min(known) < 0 < max(known):
        directions = {event.target_pre_norm > 0 for event in events
                      if (event.source_pre_norm or 0) * (event.target_pre_norm or 0) < 0}
        return len(directions) == 2
    return True


def validate_snapshots(
    snapshots: list[OpinionSnapshot], scenario: Scenario, manifest: RunManifest
) -> None:
    last_sweep = manifest.observed_sweeps(scenario)
    keys = set()
    for row in snapshots:
        if row.run_id != manifest.run_id or row.scenario_id != scenario.scenario_id:
            raise ValueError("snapshot belongs to another run or scenario")
        if row.agent_id >= scenario.n_agents or row.sweep > last_sweep:
            raise ValueError("snapshot agent or sweep is out of range")
        key = (row.sweep, row.agent_id)
        if key in keys:
            raise ValueError("duplicate snapshot")
        keys.add(key)
    if manifest.scenario_id != scenario.scenario_id:
        raise ValueError("manifest belongs to another scenario")
    if manifest.status == "completed" and len(keys) != scenario.n_agents * (last_sweep + 1):
        raise ValueError("completed run must contain every snapshot")
