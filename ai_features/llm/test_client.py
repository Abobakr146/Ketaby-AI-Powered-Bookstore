"""Tests for llm/client.py. They use a fake SDK object: no network, no cost.

Run from the project root:  python -m pytest ai_features/llm/tests
"""

from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from ai_features.llm.client import (
    LLMClient,
    LLMConfig,
    LLMConfigError,
    LLMError,
    LLMStructuredOutputError,
)

CONFIG = LLMConfig(base_url="https://example.test/v1", api_key="secret-key", model="gpt-x")
USER_MSG = [{"role": "user", "content": "Hello"}]


# ---------------------------- test helpers --------------------------------

class FakeSDK:
    """Mimics sdk.chat.completions.create(...); replays prepared outcomes."""

    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def completion(text, model="gpt-x", prompt=10, completion_tokens=5, finish_reason="stop"):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish_reason)],
        usage=SimpleNamespace(
            prompt_tokens=prompt,
            completion_tokens=completion_tokens,
            total_tokens=prompt + completion_tokens,
        ),
        model=model,
    )


class RateLimitError(Exception):
    status_code = 429

    def __init__(self, retry_after=None):
        super().__init__("rate limited")
        self.response = SimpleNamespace(headers={"retry-after": str(retry_after)} if retry_after else {})


class ServerError(Exception):
    status_code = 503


class AuthError(Exception):
    status_code = 401


class APIConnectionError(Exception):  # no status code, retried by name
    pass


def make_client(outcomes, **kwargs):
    sdk = FakeSDK(outcomes)
    delays = []
    client = LLMClient(CONFIG, sdk_client=sdk, sleep=delays.append, **kwargs)
    return client, sdk, delays


class BookInfo(BaseModel):
    title: str
    topics: list[str]


GOOD_JSON = '{"title": "Atomic Habits", "topics": ["habits", "psychology"]}'


# ---------------------------- config --------------------------------------

def test_config_from_env_reads_the_three_settings():
    config = LLMConfig.from_env(
        {"LLM_BASE_URL": " https://x/v1 ", "LLM_API_KEY": "k", "LLM_MODEL": "m"}
    )
    assert (config.base_url, config.api_key, config.model) == ("https://x/v1", "k", "m")


def test_config_missing_or_blank_settings_are_listed():
    with pytest.raises(LLMConfigError) as info:
        LLMConfig.from_env({"LLM_BASE_URL": "https://x/v1", "LLM_API_KEY": "  "})
    message = str(info.value)
    assert "LLM_API_KEY" in message and "LLM_MODEL" in message
    assert "LLM_BASE_URL" not in message


def test_api_key_is_not_in_repr():
    assert "secret-key" not in repr(CONFIG)


# ---------------------------- generate ------------------------------------

def test_generate_returns_text_usage_and_latency():
    client, sdk, delays = make_client([completion("Hi there", model="gpt-x-2025")])
    resp = client.generate(USER_MSG, max_completion_tokens=50)

    assert resp.text == "Hi there"
    assert resp.model == "gpt-x-2025"
    assert (resp.usage.prompt_tokens, resp.usage.completion_tokens, resp.usage.total_tokens) == (10, 5, 15)
    assert resp.latency_s >= 0
    assert resp.attempts == 1
    assert delays == []

    call = sdk.calls[0]
    assert call["model"] == "gpt-x"                     # model comes from the config
    assert call["messages"] == USER_MSG
    assert call["max_completion_tokens"] == 50          # options are passed through


@pytest.mark.parametrize(
    "bad_messages",
    [
        [],
        "just a string",
        [{"role": "user"}],
        [{"role": "robot", "content": "hi"}],
        [{"role": "user", "content": "   "}],
        [{"role": "user", "content": 5}],
        ["not a dict"],
    ],
)
def test_invalid_messages_raise(bad_messages):
    client, sdk, _ = make_client([])
    with pytest.raises(ValueError):
        client.generate(bad_messages)
    assert sdk.calls == []  # nothing was sent


# "messages" is not listed here on purpose: it is a named parameter of generate(),
# so Python itself raises TypeError ("multiple values for argument") before the
# client's own check could run.
@pytest.mark.parametrize("reserved", ["model", "stream"])
def test_reserved_options_are_rejected(reserved):
    client, _, _ = make_client([])
    with pytest.raises(ValueError, match="cannot be passed"):
        client.generate(USER_MSG, **{reserved: "x"})


# ---------------------------- retries -------------------------------------

def test_retries_after_rate_limit_then_succeeds():
    client, sdk, delays = make_client([RateLimitError(), completion("ok")])
    resp = client.generate(USER_MSG)
    assert resp.text == "ok"
    assert resp.attempts == 2
    assert delays == [1.0]
    assert len(sdk.calls) == 2


def test_backoff_doubles_between_attempts():
    client, _, delays = make_client([RateLimitError(), ServerError(), completion("ok")])
    client.generate(USER_MSG)
    assert delays == [1.0, 2.0]


def test_retry_after_header_is_respected_and_capped():
    client, _, delays = make_client([RateLimitError(retry_after=7), completion("ok")])
    client.generate(USER_MSG)
    assert delays == [7.0]

    client, _, delays = make_client([RateLimitError(retry_after=100), completion("ok")], max_backoff_s=5.0)
    client.generate(USER_MSG)
    assert delays == [5.0]


def test_gives_up_after_max_attempts():
    client, sdk, delays = make_client([RateLimitError(), RateLimitError(), RateLimitError()])
    with pytest.raises(LLMError, match="after 3 attempts") as info:
        client.generate(USER_MSG)
    assert info.value.status_code == 429
    assert len(sdk.calls) == 3
    assert len(delays) == 2  # no sleep after the last failure


def test_non_retryable_errors_fail_immediately():
    client, sdk, delays = make_client([AuthError("bad key")])
    with pytest.raises(LLMError, match="request failed") as info:
        client.generate(USER_MSG)
    assert info.value.status_code == 401
    assert len(sdk.calls) == 1
    assert delays == []


def test_connection_errors_and_timeouts_are_retried():
    client, sdk, _ = make_client([APIConnectionError("down"), TimeoutError(), completion("ok")])
    assert client.generate(USER_MSG).attempts == 3
    assert len(sdk.calls) == 3


def test_empty_response_raises_with_a_hint_when_cut_by_length():
    client, _, _ = make_client([completion(None, finish_reason="length")])
    with pytest.raises(LLMError, match="max-tokens"):
        client.generate(USER_MSG)

    client, _, _ = make_client([completion("", finish_reason="stop")])
    with pytest.raises(LLMError, match="empty response"):
        client.generate(USER_MSG)


# ---------------------------- structured output ---------------------------

def test_structured_returns_validated_object_with_usage():
    client, sdk, _ = make_client([completion(GOOD_JSON)])
    result = client.generate_structured(USER_MSG, BookInfo, temperature=0)

    assert result.data.title == "Atomic Habits"
    assert result.data.topics == ["habits", "psychology"]
    assert result.parse_attempts == 1
    assert result.response.usage.total_tokens == 15
    assert sdk.calls[0]["temperature"] == 0


def test_structured_accepts_fenced_json_and_chatter_around_it():
    fenced = "```json\n" + GOOD_JSON + "\n```"
    chatty = "Sure! Here you go:\n" + GOOD_JSON + "\nHope this helps."
    for reply in (fenced, chatty):
        client, _, _ = make_client([completion(reply)])
        assert client.generate_structured(USER_MSG, BookInfo).data.title == "Atomic Habits"


def test_structured_adds_schema_instruction_without_mutating_input():
    # no system message -> a new one is inserted first
    client, sdk, _ = make_client([completion(GOOD_JSON)])
    client.generate_structured(USER_MSG, BookInfo)
    first = sdk.calls[0]["messages"][0]
    assert first["role"] == "system" and "topics" in first["content"]
    assert USER_MSG == [{"role": "user", "content": "Hello"}]

    # existing system message -> the instruction is appended to it
    with_system = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Hello"}]
    client, sdk, _ = make_client([completion(GOOD_JSON)])
    client.generate_structured(with_system, BookInfo)
    sent = sdk.calls[0]["messages"]
    assert len(sent) == 2
    assert sent[0]["content"].startswith("Be brief.") and "topics" in sent[0]["content"]
    assert with_system[0]["content"] == "Be brief."


def test_structured_retries_once_with_feedback():
    bad = '{"title": "Atomic Habits"}'  # topics is missing
    client, sdk, _ = make_client([completion(bad), completion(GOOD_JSON)])
    result = client.generate_structured(USER_MSG, BookInfo)

    assert result.parse_attempts == 2
    assert result.data.topics == ["habits", "psychology"]
    second_call_messages = sdk.calls[1]["messages"]
    assert second_call_messages[-2] == {"role": "assistant", "content": bad}
    assert second_call_messages[-1]["role"] == "user"
    assert "could not be used" in second_call_messages[-1]["content"]


def test_structured_raises_after_second_invalid_reply():
    client, sdk, _ = make_client([completion("not json"), completion('{"title": 1}')])
    with pytest.raises(LLMStructuredOutputError) as info:
        client.generate_structured(USER_MSG, BookInfo)
    assert info.value.raw_text == '{"title": 1}'
    assert info.value.validation_error
    assert len(sdk.calls) == 2