"""Provider-agnostic LLM client.

Talks to any OpenAI-compatible chat-completions API (OpenAI, GitHub Models,
Groq, ...) through the official ``openai`` SDK. The provider and the model
are chosen ONLY by environment variables, so switching models is a config
change, never a code change:

    LLM_BASE_URL   e.g. https://api.openai.com/v1
    LLM_API_KEY    the API key
    LLM_MODEL      the model name (there is deliberately no default)

Usage
-----
    client = get_llm_client()
    resp = client.generate([{"role": "user", "content": "Hi"}])
    resp.text, resp.usage, resp.latency_s

    result = client.generate_structured(messages, MyPydanticModel)
    result.data        # validated MyPydanticModel instance
    result.response    # LLMResponse of the last call (usage, latency, ...)

Notes
-----
* Extra keyword arguments (``**options``) are passed straight to the SDK
  (``temperature``, ``max_completion_tokens``, ``reasoning_effort``, ...).
  Nothing is hard-coded here because different models accept different
  options. ``model``, ``messages`` and ``stream`` cannot be passed this way.
* Reasoning models spend part of the token budget on hidden reasoning. If
  you get an "empty response" error, raise the max-tokens option.
* The client is synchronous (fits Celery and Django Ninja).
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from functools import lru_cache
from numbers import Integral
from typing import Any, Callable, Generic, Mapping, Sequence, TypeVar

from pydantic import BaseModel, ValidationError

from dotenv import load_dotenv

load_dotenv()

ENV_BASE_URL = "LLM_BASE_URL"
ENV_API_KEY = "LLM_API_KEY"
ENV_MODEL = "LLM_MODEL"
_REQUIRED_ENV = (ENV_BASE_URL, ENV_API_KEY, ENV_MODEL)

_VALID_ROLES = {"system", "user", "assistant"}
_RESERVED_OPTIONS = {"model", "messages", "stream"}
_RETRYABLE_STATUS = {408, 409, 429}
_RETRYABLE_ERROR_NAMES = {
    "APITimeoutError",
    "APIConnectionError",
    "RateLimitError",
    "InternalServerError",
}
_STRUCTURED_MAX_PARSE_ATTEMPTS = 2  # first try + one retry with feedback

T = TypeVar("T", bound=BaseModel)


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------

class LLMError(Exception):
    """A request to the LLM provider failed."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class LLMConfigError(LLMError):
    """Missing or invalid configuration."""


class LLMStructuredOutputError(LLMError):
    """The model never returned output matching the requested schema."""

    def __init__(self, message: str, raw_text: str, validation_error: str) -> None:
        super().__init__(message)
        self.raw_text = raw_text
        self.validation_error = validation_error


# --------------------------------------------------------------------------
# Data classes
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    api_key: str = field(repr=False)  # never print the key
    model: str

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "LLMConfig":
        source = os.environ if env is None else env
        values = {name: (source.get(name) or "").strip() for name in _REQUIRED_ENV}
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise LLMConfigError(
                "Missing LLM settings (set these environment variables): "
                + ", ".join(missing)
            )
        return cls(
            base_url=values[ENV_BASE_URL],
            api_key=values[ENV_API_KEY],
            model=values[ENV_MODEL],
        )


@dataclass(frozen=True)
class LLMUsage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True)
class ToolCall:
    """One function selected by the model."""

    call_id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class LLMResponse:
    text: str
    model: str
    usage: LLMUsage
    latency_s: float  # duration of the successful call only
    attempts: int = 1  # how many requests were needed (retries included)
    tool_calls: tuple[ToolCall, ...] = ()


@dataclass(frozen=True)
class ToolCallResponse:
    """Response from a tool-enabled completion."""

    calls: tuple[ToolCall, ...]
    response: LLMResponse


@dataclass(frozen=True)
class StructuredResponse(Generic[T]):
    data: T
    response: LLMResponse  # the last call (the one that produced ``data``)
    parse_attempts: int = 1


# --------------------------------------------------------------------------
# Client
# --------------------------------------------------------------------------

class LLMClient:
    def __init__(
        self,
        config: LLMConfig,
        *,
        sdk_client: Any = None,
        max_attempts: int = 3,
        backoff_base_s: float = 1.0,
        max_backoff_s: float = 60.0,
        timeout_s: float = 60.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, Integral) or max_attempts < 1:
            raise ValueError(f"max_attempts must be an integer >= 1, got {max_attempts!r}")
        self._config = config
        self._max_attempts = max_attempts
        self._backoff_base_s = backoff_base_s
        self._max_backoff_s = max_backoff_s
        self._sleep = sleep
        self._sdk = sdk_client if sdk_client is not None else _build_sdk_client(config, timeout_s)

    # ---- public API ------------------------------------------------------

    def generate(self, messages: Sequence[Mapping[str, str]], **options: Any) -> LLMResponse:
        """Send a chat request and return the text plus usage and latency."""
        return self._complete(_validate_messages(messages), options)

    def generate_structured(
        self,
        messages: Sequence[Mapping[str, str]],
        schema: type[T],
        **options: Any,
    ) -> StructuredResponse[T]:
        """Ask for JSON matching ``schema`` and return it validated.

        If the first reply is not valid, the model gets the validation error
        and one more chance. After that LLMStructuredOutputError is raised.
        """
        base = _with_schema_instruction(_validate_messages(messages), schema)
        conversation = base
        last_response: LLMResponse | None = None
        last_error = ""

        for parse_attempt in range(1, _STRUCTURED_MAX_PARSE_ATTEMPTS + 1):
            response = self._complete(conversation, options)
            try:
                data = schema.model_validate_json(_extract_json(response.text))
            except ValidationError as exc:
                last_response = response
                last_error = _short(str(exc))
                conversation = base + [
                    {"role": "assistant", "content": response.text},
                    {
                        "role": "user",
                        "content": (
                            f"Your previous reply could not be used: {last_error}\n"
                            "Reply again with ONLY the corrected JSON object."
                        ),
                    },
                ]
                continue
            return StructuredResponse(data=data, response=response, parse_attempts=parse_attempt)

        assert last_response is not None
        raise LLMStructuredOutputError(
            f"The model did not return valid {schema.__name__} JSON after "
            f"{_STRUCTURED_MAX_PARSE_ATTEMPTS} attempts: {last_error}",
            raw_text=last_response.text,
            validation_error=last_error,
        )

    def generate_tool_calls(
        self,
        messages: Sequence[Mapping[str, str]],
        tools: Sequence[Mapping[str, Any]],
        *,
        tool_choice: str | Mapping[str, Any] = "required",
        **options: Any,
    ) -> ToolCallResponse:
        """Ask an OpenAI-compatible model to select one or more tools."""
        if not tools:
            raise ValueError("tools must contain at least one tool definition")
        if "tools" in options or "tool_choice" in options:
            raise ValueError("Pass tools and tool_choice through named arguments only")

        options = dict(options)
        options["tools"] = list(tools)
        options["tool_choice"] = tool_choice
        response = self._complete(
            _validate_messages(messages),
            options,
            allow_tool_calls=True,
        )
        if not response.tool_calls:
            raise LLMError("The model returned no tool call")
        return ToolCallResponse(calls=response.tool_calls, response=response)

    # ---- internals ---------------------------------------------------------

    def _complete(
        self,
        messages: list[dict[str, str]],
        options: Mapping[str, Any],
        *,
        allow_tool_calls: bool = False,
    ) -> LLMResponse:
        reserved = _RESERVED_OPTIONS.intersection(options)
        if reserved:
            raise ValueError(f"These options cannot be passed per call: {sorted(reserved)}")

        last_exc: Exception | None = None
        for attempt in range(1, self._max_attempts + 1):
            started = time.perf_counter()
            try:
                raw = self._sdk.chat.completions.create(
                    model=self._config.model, messages=messages, **options
                )
            except Exception as exc:  # classified below
                if not _is_retryable(exc):
                    raise LLMError(
                        f"LLM request failed: {exc}",
                        status_code=getattr(exc, "status_code", None),
                    ) from exc
                last_exc = exc
                if attempt < self._max_attempts:
                    self._sleep(self._delay_before_retry(attempt, exc))
                continue
            return self._to_response(
                raw,
                time.perf_counter() - started,
                attempt,
                allow_empty=allow_tool_calls,
            )

        raise LLMError(
            f"LLM request failed after {self._max_attempts} attempts: {last_exc}",
            status_code=getattr(last_exc, "status_code", None),
        ) from last_exc

    def _delay_before_retry(self, attempt: int, exc: Exception) -> float:
        backoff = self._backoff_base_s * (2 ** (attempt - 1))
        retry_after = _retry_after_seconds(exc) or 0.0
        return min(max(backoff, retry_after), self._max_backoff_s)

    def _to_response(
        self,
        raw: Any,
        latency_s: float,
        attempts: int,
        *,
        allow_empty: bool = False,
    ) -> LLMResponse:
        choices = getattr(raw, "choices", None) or []
        choice = choices[0] if choices else None
        message = getattr(choice, "message", None)
        text = getattr(message, "content", None)
        tool_calls = _parse_tool_calls(getattr(message, "tool_calls", None))
        if not text and not allow_empty:
            reason = getattr(choice, "finish_reason", None)
            hint = (
                " The token limit was reached, possibly by hidden reasoning tokens;"
                " try raising the max-tokens option."
                if reason == "length"
                else ""
            )
            raise LLMError(f"The model returned an empty response (finish_reason={reason!r}).{hint}")
        text = text or ""

        usage_raw = getattr(raw, "usage", None)
        prompt = getattr(usage_raw, "prompt_tokens", None)
        completion = getattr(usage_raw, "completion_tokens", None)
        total = getattr(usage_raw, "total_tokens", None)
        if total is None and isinstance(prompt, int) and isinstance(completion, int):
            total = prompt + completion

        return LLMResponse(
            text=text,
            model=getattr(raw, "model", None) or self._config.model,
            usage=LLMUsage(prompt, completion, total),
            latency_s=latency_s,
            attempts=attempts,
            tool_calls=tool_calls,
        )


@lru_cache(maxsize=1)
def get_llm_client() -> LLMClient:
    """Shared client built from the environment (cached per process)."""
    return LLMClient(LLMConfig.from_env())


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _build_sdk_client(config: LLMConfig, timeout_s: float) -> Any:
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise LLMConfigError("The 'openai' package is required: pip install openai") from exc
    # max_retries=0: retries are handled by LLMClient so they are counted and logged
    return OpenAI(
        base_url=config.base_url,
        api_key=config.api_key,
        timeout=timeout_s,
        max_retries=0,
    )


def _validate_messages(messages: Sequence[Mapping[str, str]]) -> list[dict[str, str]]:
    if isinstance(messages, (str, bytes)) or not isinstance(messages, Sequence) or len(messages) == 0:
        raise ValueError("messages must be a non-empty list of {'role', 'content'} dicts")
    cleaned: list[dict[str, str]] = []
    for index, message in enumerate(messages):
        if not isinstance(message, Mapping):
            raise ValueError(f"messages[{index}] must be a dict with 'role' and 'content'")
        role = message.get("role")
        content = message.get("content")
        if role not in _VALID_ROLES:
            raise ValueError(f"messages[{index}]['role'] must be one of {sorted(_VALID_ROLES)}, got {role!r}")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"messages[{index}]['content'] must be a non-empty string")
        cleaned.append({"role": role, "content": content})
    return cleaned


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        return status in _RETRYABLE_STATUS or status >= 500
    return type(exc).__name__ in _RETRYABLE_ERROR_NAMES


def _parse_tool_calls(raw_calls: Any) -> tuple[ToolCall, ...]:
    """Convert SDK tool-call objects into validated plain dataclasses."""
    parsed: list[ToolCall] = []
    for index, raw_call in enumerate(raw_calls or ()):
        function = getattr(raw_call, "function", None)
        name = str(getattr(function, "name", "") or "").strip()
        raw_arguments = getattr(function, "arguments", "{}") or "{}"
        if not name:
            raise LLMError(f"Tool call {index} has no function name")
        try:
            arguments = (
                raw_arguments
                if isinstance(raw_arguments, dict)
                else json.loads(str(raw_arguments))
            )
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise LLMError(
                f"Tool {name!r} returned invalid JSON arguments"
            ) from exc
        if not isinstance(arguments, dict):
            raise LLMError(f"Tool {name!r} arguments must be a JSON object")
        parsed.append(
            ToolCall(
                call_id=str(getattr(raw_call, "id", "") or f"call_{index}"),
                name=name,
                arguments=arguments,
            )
        )
    return tuple(parsed)


def _retry_after_seconds(exc: Exception) -> float | None:
    headers = getattr(getattr(exc, "response", None), "headers", None)
    if not headers:
        return None
    try:
        return float(headers.get("retry-after"))
    except (TypeError, ValueError):
        return None


def _with_schema_instruction(messages: list[dict[str, str]], schema: type[BaseModel]) -> list[dict[str, str]]:
    instruction = (
        "Reply with ONLY one JSON object that conforms to the JSON Schema below. "
        "No prose and no markdown code fences.\n"
        + json.dumps(schema.model_json_schema(), ensure_ascii=False)
    )
    if messages[0]["role"] == "system":
        merged = {"role": "system", "content": messages[0]["content"] + "\n\n" + instruction}
        return [merged] + messages[1:]
    return [{"role": "system", "content": instruction}] + messages


def _extract_json(text: str) -> str:
    """Return the outermost {...} block (drops code fences or chatter around it)."""
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        return text[start : end + 1]
    return text.strip()


def _short(text: str, limit: int = 1500) -> str:
    return text if len(text) <= limit else text[:limit] + "..."
