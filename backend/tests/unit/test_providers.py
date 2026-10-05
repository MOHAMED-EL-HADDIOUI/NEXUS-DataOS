"""Provider abstraction tests: retries, error taxonomy, redaction, bounds. No network."""

import pytest

from nexus.adapters.model_gateway.providers import (
    OpenAICompatibleProvider,
    ProviderConfig,
    ProviderError,
    provider_for,
    redact,
    required_key_env,
)


class FakeResp:
    def __init__(self, status, payload=None, headers=None):
        self.status_code = status
        self._payload = payload if payload is not None else {}
        self.headers = headers or {}
        self.text = "boom"

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class FakeClient:
    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    async def post(self, *a, **k):
        self.calls += 1
        item = self.script[min(self.calls - 1, len(self.script) - 1)]
        if isinstance(item, Exception):
            raise item
        return item

    async def aclose(self):
        pass


def cfg(**kw):
    base = {"name": "openai", "model": "gpt-4o-mini", "timeout_s": 5.0, "max_retries": 2, "backoff_base_s": 0.0}
    base.update(kw)
    return ProviderConfig(**base)


@pytest.mark.asyncio
async def test_retry_then_success_on_429(monkeypatch):

    monkeypatch.setenv("OPENAI_API_KEY", "test-key-123")
    p = OpenAICompatibleProvider("openai", "https://api.openai.com/v1", "OPENAI_API_KEY")
    ok = {
        "choices": [{"message": {"content": '{"sql": "SELECT 1"}'}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }
    client = FakeClient([FakeResp(429, {}, {"retry-after": "0"}), FakeResp(200, ok)])
    out = await p.complete_text("sys", "user", cfg(), client=client)
    assert out["text"] == '{"sql": "SELECT 1"}'
    assert (out["in"], out["out"]) == (10, 5)
    assert client.calls == 2


@pytest.mark.asyncio
async def test_auth_not_retried_and_redacted(monkeypatch):

    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-xyz")
    p = OpenAICompatibleProvider("openai", "https://api.openai.com/v1", "OPENAI_API_KEY")
    client = FakeClient([FakeResp(401), FakeResp(401)])
    with pytest.raises(ProviderError) as ei:
        await p.complete_text("sys", "user", cfg(max_retries=3), client=client)
    assert ei.value.category == "auth" and not ei.value.retryable
    assert client.calls == 1  # no retry on auth
    assert "sk-secret-xyz" not in str(ei.value)


@pytest.mark.asyncio
async def test_timeout_category(monkeypatch):
    import httpx

    monkeypatch.setenv("OPENAI_API_KEY", "k")
    p = OpenAICompatibleProvider("openai", "https://api.openai.com/v1", "OPENAI_API_KEY")
    client = FakeClient(
        [httpx.TimeoutException("slow"), httpx.TimeoutException("slow"), httpx.TimeoutException("slow")]
    )
    with pytest.raises(ProviderError) as ei:
        await p.complete_text("sys", "user", cfg(max_retries=1, backoff_base_s=0.0), client=client)
    assert ei.value.category == "timeout"
    assert client.calls == 2  # initial + 1 retry, bounded


def test_redact_patterns():
    assert redact("key sk-abcdef123456 rest") == "key [REDACTED] rest"
    assert redact("Bearer abcdef", ["abcdef"]) == "Bearer [REDACTED]"


def test_factory_and_keys():
    assert provider_for("deepseek").name == "deepseek"
    assert provider_for("QWEN").name == "qwen"
    assert provider_for("GEMINI").name == "gemini"
    assert provider_for("nvidia").name == "nvidia"
    assert required_key_env("openai") == "OPENAI_API_KEY"
    assert required_key_env("nvidia") == "NVIDIA_API_KEY"
    assert required_key_env("ollama") == ""
    with pytest.raises(ProviderError):
        provider_for("nope")


@pytest.mark.asyncio
async def test_missing_key_fails_fast():
    import os

    os.environ.pop("DEEPSEEK_API_KEY", None)
    p = provider_for("deepseek")
    with pytest.raises(ProviderError) as ei:
        await p.complete_text("s", "u", cfg(name="deepseek", model="deepseek-chat"))
    assert ei.value.category == "auth"


def test_gateway_pricing_prefers_config():
    from nexus.adapters.model_gateway.builtin import BuiltinModelGateway

    gw = BuiltinModelGateway(config_path="definitely-missing.yaml")
    assert gw._price("gpt-4o-mini") == (0.00015, 0.00015, 0.0)  # code fallback
    gw.cfg = {"pricing": {"gpt-4o-mini": {"in": 1.0, "out": 2.0, "cached": 0.5}}}
    assert gw._price("gpt-4o-mini") == (1.0, 2.0, 0.5)  # config wins (server-side versioned)
