from abc import abstractmethod
from http import HTTPStatus
from threading import Lock
from time import perf_counter, sleep

import httpx
from langchain.agents import create_agent
from langchain.agents.structured_output import ProviderStrategy, StructuredOutputError
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

from opinionlab.schemas import LLMCall
from opinionlab.storage import append_jsonl, content_hash, prompt_hash

from .agent import normalized_sentences
from .budget import BudgetExceeded, CacheMode, OpenAIBudget
from .schemas import Opinion, ReviewReply, ScoredReply, WriteReply


_attempt_log_lock = Lock()


class ActionError(RuntimeError):
    pass


class ChatCompletionsModel(BaseChatModel):
    client: httpx.Client = Field(exclude=True)
    model_id: str
    options: dict = Field(default_factory=dict)
    trace: dict = Field(default_factory=dict, exclude=True)

    def bind_tools(self, tools, **kwargs):
        if tools:
            raise ValueError("The simulation does not use tools")
        return self.bind(**kwargs)

    @abstractmethod
    def _complete(self, request):
        """Return a Chat Completions response for one simulation attempt."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        messages = [{"role": "user", "content": message.content} for message in messages]
        request = {
            "model": self.model_id,
            "messages": messages,
            **self.options,
            "response_format": kwargs["response_format"],
        }
        self.trace["request"] = request
        data = self._complete(request)
        choice = data["choices"][0]
        usage = data.get("usage") or {}
        self.trace.update(
            response_text=choice["message"].get("content") or "",
            finish_reason=choice.get("finish_reason"),
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            cached_input_tokens=(usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
            provider_request_id=self.trace.get("provider_request_id") or data.get("id"),
            timings=data.get("timings"),
        )
        if self.trace["finish_reason"] != "stop":
            raise ValueError(f"Unexpected finish reason: {self.trace['finish_reason']}")
        if ("prompt_tokens_checked" in self.trace and
                self.trace["input_tokens"] not in (None, self.trace["prompt_tokens_checked"])):
            raise ActionError("prompt_token_count_mismatch")
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.trace["response_text"]))])


class LlamaChat(ChatCompletionsModel):
    context_size: int

    @property
    def _llm_type(self):
        return "llama.cpp"

    def post(self, path, payload):
        response = self.client.post(path, json=payload)
        if path == "/v1/chat/completions" or response.is_error:
            self.trace["raw_response"] = response.text
        response.raise_for_status()
        return response.json()

    def _complete(self, request):
        messages = request["messages"]
        rendered = self.post("/apply-template", {"messages": messages})["prompt"]
        tokens = self.post("/tokenize", {
            "content": rendered, "add_special": True, "parse_special": True,
        })["tokens"]
        self.trace.update(rendered_prompt=rendered, prompt_tokens_checked=len(tokens))
        if len(tokens) + request["max_tokens"] > self.context_size:
            raise ActionError("context_limit")

        return self.post("/v1/chat/completions", request)


def _has_cache_breakpoint(value):
    if isinstance(value, dict):
        return "prompt_cache_breakpoint" in value or any(_has_cache_breakpoint(v) for v in value.values())
    if isinstance(value, list):
        return any(_has_cache_breakpoint(v) for v in value)
    return False


class OpenAIChat(ChatCompletionsModel):
    budget: OpenAIBudget | None = Field(default=None, exclude=True)

    @property
    def _llm_type(self):
        return "openai"

    def _complete(self, request):
        # Keep the nonempty-text check in Pydantic, outside OpenAI's schema subset.
        request["response_format"]["json_schema"]["schema"]["properties"]["text"].pop("minLength", None)
        cache_mode = CacheMode.AUTOMATIC
        if self.budget:
            try:
                reservation = self.budget.reserve(request["max_completion_tokens"])
            except BudgetExceeded:
                # Explicit mode with no breakpoints guarantees ordinary input pricing.
                if _has_cache_breakpoint(request) or request.get("tools"):
                    raise ActionError("Cannot disable caching for a request with breakpoints or tools")
                cache_mode = CacheMode.DISABLED
                reservation = self.budget.reserve(request["max_completion_tokens"], cache_mode)
                request["prompt_cache_options"] = {"mode": cache_mode.value}
        response = self.client.post("/v1/chat/completions", json=request)
        status = response.status_code
        if status in (HTTPStatus.BAD_REQUEST, HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN,
                      HTTPStatus.NOT_FOUND, HTTPStatus.METHOD_NOT_ALLOWED, HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                      HTTPStatus.UNSUPPORTED_MEDIA_TYPE, HTTPStatus.UNPROCESSABLE_ENTITY, HTTPStatus.TOO_MANY_REQUESTS):
            if self.budget:
                self.budget.reject(reservation)
            # Error messages can echo credentials. Only include recognized public error codes.
            try:
                code = response.json()["error"]["code"]
            except (ValueError, KeyError, TypeError):
                code = None
            if code in ("insufficient_quota", "invalid_api_key", "billing_hard_limit_reached",
                        "organization_deactivated", "model_not_found", "insufficient_permissions"):
                raise ActionError(f"OpenAI HTTP {status}: {code}")
        response.raise_for_status()
        self.trace["raw_response"] = response.text
        data = response.json()
        if self.budget:
            self.budget.settle(reservation, data.get("usage") or {}, cache_mode)
        self.trace.update(model_revision=data.get("model"), provider_request_id=response.headers.get("x-request-id"))
        return data


def seed_for(seed, event_id, role, attempt):
    digest = content_hash(dict(seed=seed, event_id=event_id, role=role, attempt=attempt))
    return int(digest[:8], 16) % (2**32 - 1)


def generate(chat, directory, manifest, seed, event_id, agent_id, role, prompt, expected=None, previous_sentences=None):
    # Share the HTTP connection pool and budget, but isolate each call's mutable trace.
    chat = chat.model_copy(update={"trace": {}, "options": chat.options.copy()})
    schema = WriteReply if role == "speaker" else ReviewReply
    if event_id != 0 and manifest.model.parameters.get("blind_start"):
        schema = ScoredReply
    strategy = ProviderStrategy(schema, strict=True if isinstance(chat, OpenAIChat) else None)
    agent = create_agent(chat, tools=[], response_format=strategy)
    correction = ""
    for retry in range(3):
        request_seed = None
        if manifest.llm_seed_supported:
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
            if previous_sentences is not None:
                seen = previous_sentences.copy()
                for sentence in normalized_sentences(reply.text):
                    if sentence in seen:
                        raise ValueError("repeated_sentence")
                    seen.add(sentence)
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
            if schema is ScoredReply:
                correction = "\nPodaj krótki tekst oraz score od -1 do 1 z dokładnością do 0,01 albo null."
            if error == "write_state_mismatch":
                correction = f"\nW polu opinion podaj dokładnie: {expected.model_dump_json()}."
            elif error == "repeated_sentence":
                correction = f"\nZdanie „{sentence}” już się pojawiło. Napisz odpowiedź własnymi, nowymi słowami."
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            fatal = True

        trace = {"request": {}, "response_text": "", "model_revision": manifest.model_revision, **chat.trace}
        call = LLMCall(
            **trace, call_id=f"{event_id}-{role}-{retry + 1}", run_id=manifest.run_id,
            event_id=event_id, agent_id=agent_id, call_purpose=role,
            provider=manifest.provider, model_id=chat.model_id,
            temperature=chat.options.get("temperature"), seed_requested=request_seed,
            prompt_text=actual_prompt, prompt_hash=prompt_hash(actual_prompt),
            latency_ms=(perf_counter() - started) * 1000, retry_count=retry,
            status="failed" if error is not None else "ok", error=error,
        )
        with _attempt_log_lock:
            append_jsonl(directory / "attempts.jsonl", call)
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
