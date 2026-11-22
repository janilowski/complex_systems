from time import perf_counter, sleep

import httpx
from langchain.agents import create_agent
from langchain.agents.structured_output import ProviderStrategy, StructuredOutputError
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field, ValidationError

from opinionlab.schemas import LLMCall
from opinionlab.storage import append_jsonl, content_hash, prompt_hash

from .schemas import Opinion, ReviewReply, WriteReply


class ActionError(RuntimeError):
    pass


class LlamaChat(BaseChatModel):
    client: httpx.Client = Field(exclude=True)
    model_id: str
    context_size: int
    options: dict = Field(default_factory=dict)
    trace: dict = Field(default_factory=dict, exclude=True)

    @property
    def _llm_type(self):
        return "llama.cpp"

    def bind_tools(self, tools, **kwargs):
        if tools:
            raise ValueError("The simulation does not use tools")
        return self.bind(**kwargs)

    def post(self, path, payload):
        response = self.client.post(path, json=payload)
        if path == "/v1/chat/completions" or response.is_error:
            self.trace["raw_response"] = response.text
        response.raise_for_status()
        return response.json()

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        messages = [{"role": "user", "content": message.content} for message in messages]
        request = {
            "model": self.model_id,
            "messages": messages,
            **self.options,
            "response_format": kwargs["response_format"],
        }
        self.trace["request"] = request
        rendered = self.post("/apply-template", {"messages": messages})["prompt"]
        tokens = self.post("/tokenize", {
            "content": rendered, "add_special": True, "parse_special": True,
        })["tokens"]
        self.trace.update(rendered_prompt=rendered, prompt_tokens_checked=len(tokens))
        if len(tokens) + request["max_tokens"] > self.context_size:
            raise ActionError("context_limit")

        data = self.post("/v1/chat/completions", request)
        choice = data["choices"][0]
        self.trace.update(
            response_text=choice["message"].get("content") or "",
            finish_reason=choice.get("finish_reason"),
            input_tokens=data.get("usage", {}).get("prompt_tokens"),
            output_tokens=data.get("usage", {}).get("completion_tokens"),
            cached_input_tokens=data.get("usage", {}).get("prompt_tokens_details", {}).get("cached_tokens"),
            provider_request_id=data.get("id"),
            timings=data.get("timings"),
        )
        if self.trace["finish_reason"] != "stop":
            raise ValueError(f"Unexpected finish reason: {self.trace['finish_reason']}")
        if self.trace["input_tokens"] not in (None, len(tokens)):
            raise ActionError("prompt_token_count_mismatch")
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.trace["response_text"]))])


def seed_for(seed, event_id, role, attempt):
    digest = content_hash(dict(seed=seed, event_id=event_id, role=role, attempt=attempt))
    return int(digest[:8], 16) % (2**32 - 1)


def generate(chat, directory, manifest, seed, event_id, agent_id, role, prompt, expected=None):
    schema = WriteReply if role == "speaker" else ReviewReply
    agent = create_agent(chat, tools=[], response_format=ProviderStrategy(schema))
    correction = ""
    for retry in range(3):
        request_seed = seed_for(seed, event_id, role, retry)
        chat.options["seed"] = request_seed
        chat.trace.clear()
        actual_prompt = prompt + correction
        started = perf_counter()
        error = None
        transient = False
        fatal = False
        try:
            reply = agent.invoke(
                {"messages": [{"role": "user", "content": actual_prompt}]},
                config={"recursion_limit": 4, "callbacks": []},
            )["structured_response"]
            if expected is not None and reply.opinion != expected:
                raise ValueError("write_state_mismatch")
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            transient = isinstance(exc, httpx.TransportError) or exc.response.status_code in (
                408, 429, 500, 502, 503, 504,
            )
            error = f"{type(exc).__name__}: {exc}"
            fatal = not transient
        except ActionError as exc:
            error = str(exc)
            fatal = True
        except (ValueError, StructuredOutputError) as exc:
            error = str(exc)
            correction = ("\nPowtórz odpowiedź w wymaganym formacie. "
                          "Użyj krótkiego tekstu i zgodnej pary position oraz strength.")
            if error == "write_state_mismatch":
                correction = f"\nW polu opinion podaj dokładnie: {expected.model_dump_json()}."
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            fatal = True

        trace = {"request": {}, "response_text": "", **chat.trace}
        append_jsonl(directory / "attempts.jsonl", LLMCall(
            **trace, call_id=f"{event_id}-{role}-{retry + 1}", run_id=manifest.run_id,
            event_id=event_id, agent_id=agent_id, call_purpose=role,
            provider="llama.cpp", model_id=chat.model_id, model_revision=manifest.model_revision,
            temperature=chat.options["temperature"], seed_requested=request_seed,
            prompt_text=actual_prompt, prompt_hash=prompt_hash(actual_prompt),
            latency_ms=(perf_counter() - started) * 1000, retry_count=retry,
            status="failed" if error is not None else "ok", error=error,
        ))
        if error is None:
            return reply
        if fatal:
            break
        if transient and retry < 2:
            sleep(0.25 * 2 ** retry)
    raise ActionError(error)


def probe(generate_reply):
    expected = Opinion(position="support", strength=1)
    prompt = ('Zwróć krótki tekst po polsku popierający pracę zdalną oraz '
              'opinion z position równym support i strength równym 1.')
    generate_reply(0, 0, "speaker", prompt, expected)
    if generate_reply(0, 0, "listener", prompt).opinion != expected:
        raise ActionError("probe_listener_state_mismatch")
    malformed = [
        {"text": "Popieram", "opinion": {"position": "support", "strength": value}}
        for value in ("1", 1.0, True, 0)
    ] + [
        {"text": "Popieram", "opinion": {"position": "yes", "strength": 1}},
        {"text": "Popieram"},
        {"text": " ", "opinion": expected.model_dump()},
        {"text": "Popieram", "opinion": expected.model_dump(), "extra": True},
    ]
    for schema in (WriteReply, ReviewReply):
        for invalid in malformed:
            try:
                schema.model_validate(invalid)
            except ValidationError:
                continue
            raise ActionError("Malformed reply accepted during capability probe")
