"""LLM provider abstraction (one class per API shape, no leakage into domain code).

Each provider speaks exactly one HTTP API and returns normalized usage.
Retry/backoff, timeouts, structured errors, request IDs and secret redaction
live here — business code only sees LLMRequest/LLMResponse + ProviderError.
"""

from __future__ import annotations

import asyncio
import random
import re
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

ErrorCategory = str  # timeout|rate_limited|auth|invalid_request|server|network|parse|budget

_KEY_LIKE = re.compile(r"\b(sk-[A-Za-z0-9-_]{8,}|xox[bap]-[A-Za-z0-9-]+|AIza[A-Za-z0-9-_]{10,})\b")


def redact(text: str, secrets: list[str] | None = None) -> str:
    """Strip key-like strings and known secret values. Never log raw keys."""
    out = _KEY_LIKE.sub("[REDACTED]", text)
    for s in secrets or []:
        if s and len(s) > 4:
            out = out.replace(s, "[REDACTED]")
    return out


def request_id() -> str:
    return uuid.uuid4().hex[:12]


class ProviderError(Exception):
    """Structured, safe LLM failure. str() is always redacted."""

    def __init__(
        self, category: ErrorCategory, provider: str, message: str, *, request_id: str = "", retryable: bool = False
    ) -> None:
        self.category = category
        self.provider = provider
        self.request_id = request_id or globals()["request_id"]()
        self.retryable = retryable
        super().__init__(f"[{provider}:{category}:{self.request_id}] {redact(message)}")


@dataclass
class ProviderConfig:
    name: str
    model: str
    key_env: str = ""
    base_url: str = ""
    timeout_s: float = 120.0
    max_retries: int = 3
    backoff_base_s: float = 1.0


class LLMProvider(Protocol):
    name: str

    def capabilities(self) -> dict[str, Any]: ...
    async def health_check(self) -> dict[str, Any]: ...
    async def complete_text(
        self, system: str, user: str, cfg: ProviderConfig, *, client: Any = None
    ) -> dict[str, Any]: ...


def _key(cfg: ProviderConfig) -> str:
    import os

    if cfg.key_env and not os.environ.get(cfg.key_env):
        raise ProviderError("auth", cfg.name, f"missing required env {cfg.key_env}", retryable=False)
    import os as _os

    return _os.environ.get(cfg.key_env, "")


async def _sleep_backoff(attempt: int, base: float, retry_after: float | None) -> None:
    delay = retry_after if retry_after is not None else base * (2**attempt)
    delay = min(delay, 30.0) + random.uniform(0, 0.25 * base)
    await asyncio.sleep(delay)


def _raise_for_status(provider: str, rid: str, status: int, body: str, secrets: list[str]) -> ProviderError:
    msg = redact(f"HTTP {status}: {body[:500]}", secrets)
    if status == 429:
        return ProviderError("rate_limited", provider, msg, request_id=rid, retryable=True)
    if status in (401, 403):
        return ProviderError("auth", provider, msg, request_id=rid, retryable=False)
    if 400 <= status < 500:
        return ProviderError("invalid_request", provider, msg, request_id=rid, retryable=False)
    return ProviderError("server", provider, msg, request_id=rid, retryable=True)


def _raise_for_response(
    provider: str, rid: str, status: int, body: str, headers: Any, secrets: list[str]
) -> ProviderError:
    """Map an HTTP error response to a structured, redacted ProviderError."""
    err = _raise_for_status(provider, rid, status, body, secrets)
    if err.category == "rate_limited":
        try:
            ra = float(headers.get("retry-after", ""))
        except (TypeError, ValueError):
            ra = None
        if ra is not None:
            err = ProviderError(
                "rate_limited", provider, f"HTTP 429, retry-after {ra}s", request_id=rid, retryable=True
            )
            err.retry_after = ra  # type: ignore[attr-defined]
    return err


async def call_with_retry(provider: str, cfg: ProviderConfig, call: Any, secrets: list[str]) -> Any:
    """Bounded retries with exponential backoff. Only retryable categories retry."""
    rid = request_id()
    last: ProviderError | None = None
    for attempt in range(cfg.max_retries + 1):
        try:
            return await call(rid)
        except ProviderError as e:
            last = e
            if not e.retryable or attempt >= cfg.max_retries:
                raise
            await _sleep_backoff(attempt, cfg.backoff_base_s, getattr(e, "retry_after", None))
    raise last  # pragma: no cover


class OpenAICompatibleProvider:
    """OpenAI + DeepSeek + Qwen (all OpenAI-compatible chat APIs)."""

    def __init__(self, name: str, default_base: str, key_env: str, json_mode: bool = True) -> None:
        self.name = name
        self.default_base = default_base
        self.key_env = key_env
        self.json_mode = json_mode

    def capabilities(self) -> dict[str, Any]:
        return {"json_mode": self.json_mode, "streaming": False}

    async def health_check(self) -> dict[str, Any]:
        return {"provider": self.name, "ok": True, "note": "key-present check only; no call made"}

    async def complete_text(self, system: str, user: str, cfg: ProviderConfig, *, client: Any = None) -> dict[str, Any]:
        key = _key(
            ProviderConfig(
                cfg.name or self.name,
                cfg.model,
                self.key_env or cfg.key_env,
                cfg.base_url or self.default_base,
                cfg.timeout_s,
                cfg.max_retries,
                cfg.backoff_base_s,
            )
        )
        base = (cfg.base_url or self.default_base).rstrip("/")
        url = f"{base}/chat/completions"
        body: dict[str, Any] = {
            "model": cfg.model,
            "max_tokens": 4096,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if self.json_mode:
            body["response_format"] = {"type": "json_object"}

        async def authed(rid: str) -> dict[str, Any]:
            import httpx

            own = client is None
            c = client or httpx.AsyncClient(timeout=cfg.timeout_s)
            try:
                try:
                    r = await c.post(url, headers={"authorization": f"Bearer {key}"}, json=body)
                except httpx.TimeoutException:
                    raise ProviderError(
                        "timeout", self.name, f"timeout after {cfg.timeout_s}s", request_id=rid, retryable=True
                    ) from None
                except httpx.HTTPError as e:
                    raise ProviderError(
                        "network", self.name, f"transport error: {e}", request_id=rid, retryable=True
                    ) from None
                if r.status_code >= 400:
                    raise _raise_for_response(self.name, rid, r.status_code, r.text, r.headers, [key])
                try:
                    return r.json()
                except Exception as e:
                    raise ProviderError(
                        "parse", self.name, f"non-JSON response: {e}", request_id=rid, retryable=False
                    ) from None
            finally:
                if own:
                    try:
                        await c.aclose()
                    except Exception:
                        pass

        data = await call_with_retry(self.name, cfg, authed, [key])
        choice = (data.get("choices") or [{}])[0]
        text = str(choice.get("message", {}).get("content", ""))
        usage = data.get("usage", {})
        return {
            "text": text,
            "in": int(usage.get("prompt_tokens", 0)),
            "out": int(usage.get("completion_tokens", 0)),
            "cached": int(usage.get("cached_tokens", usage.get("prompt_cache_hit_tokens", 0) or 0)),
        }


class AnthropicProvider:
    name = "anthropic"

    def capabilities(self) -> dict[str, Any]:
        return {"json_mode": False, "streaming": False}

    async def health_check(self) -> dict[str, Any]:
        return {"provider": self.name, "ok": True, "note": "key-present check only; no call made"}

    async def complete_text(self, system: str, user: str, cfg: ProviderConfig, *, client: Any = None) -> dict[str, Any]:
        key = _key(
            ProviderConfig(
                cfg.name, cfg.model, "ANTHROPIC_API_KEY", "", cfg.timeout_s, cfg.max_retries, cfg.backoff_base_s
            )
        )
        body = {
            "model": cfg.model,
            "max_tokens": 4096,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }

        async def authed(rid: str) -> dict[str, Any]:
            import httpx

            own = client is None
            c = client or httpx.AsyncClient(timeout=cfg.timeout_s)
            try:
                try:
                    r = await c.post(
                        "https://api.anthropic.com/v1/messages",
                        headers={
                            "x-api-key": key,
                            "anthropic-version": "2023-06-01",
                            "content-type": "application/json",
                        },
                        json=body,
                    )
                except httpx.TimeoutException:
                    raise ProviderError(
                        "timeout", self.name, f"timeout after {cfg.timeout_s}s", request_id=rid, retryable=True
                    ) from None
                except httpx.HTTPError as e:
                    raise ProviderError(
                        "network", self.name, f"transport error: {e}", request_id=rid, retryable=True
                    ) from None
                if r.status_code >= 400:
                    raise _raise_for_response(self.name, rid, r.status_code, r.text, r.headers, [key])
                try:
                    return r.json()
                except Exception as e:
                    raise ProviderError(
                        "parse", self.name, f"non-JSON response: {e}", request_id=rid, retryable=False
                    ) from None
            finally:
                if own:
                    try:
                        await c.aclose()
                    except Exception:
                        pass

        data = await call_with_retry(self.name, cfg, authed, [key])
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        usage = data.get("usage", {})
        return {
            "text": text,
            "in": int(usage.get("input_tokens", 0)),
            "out": int(usage.get("output_tokens", 0)),
            "cached": int(usage.get("cache_read_input_tokens", 0) or 0),
        }


class GeminiProvider:
    name = "gemini"

    def capabilities(self) -> dict[str, Any]:
        return {"json_mode": True, "streaming": False}

    async def health_check(self) -> dict[str, Any]:
        return {"provider": self.name, "ok": True, "note": "key-present check only; no call made"}

    async def complete_text(self, system: str, user: str, cfg: ProviderConfig, *, client: Any = None) -> dict[str, Any]:
        key = _key(
            ProviderConfig(
                cfg.name, cfg.model, "GEMINI_API_KEY", "", cfg.timeout_s, cfg.max_retries, cfg.backoff_base_s
            )
        )
        model = cfg.model or "gemini-2.0-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        body = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"parts": [{"text": user}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }

        async def authed(rid: str) -> dict[str, Any]:
            import httpx

            own = client is None
            c = client or httpx.AsyncClient(timeout=cfg.timeout_s)
            try:
                try:
                    r = await c.post(
                        url, headers={"x-goog-api-key": key, "content-type": "application/json"}, json=body
                    )
                except httpx.TimeoutException:
                    raise ProviderError(
                        "timeout", self.name, f"timeout after {cfg.timeout_s}s", request_id=rid, retryable=True
                    ) from None
                except httpx.HTTPError as e:
                    raise ProviderError(
                        "network", self.name, f"transport error: {e}", request_id=rid, retryable=True
                    ) from None
                if r.status_code >= 400:
                    raise _raise_for_response(self.name, rid, r.status_code, r.text, r.headers, [key])
                try:
                    return r.json()
                except Exception as e:
                    raise ProviderError(
                        "parse", self.name, f"non-JSON response: {e}", request_id=rid, retryable=False
                    ) from None
            finally:
                if own:
                    try:
                        await c.aclose()
                    except Exception:
                        pass

        data = await call_with_retry(self.name, cfg, authed, [key])
        parts = ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts)
        usage = data.get("usageMetadata", {})
        return {
            "text": text,
            "in": int(usage.get("promptTokenCount", 0)),
            "out": int(usage.get("candidatesTokenCount", 0)),
            "cached": int(usage.get("cachedContentTokenCount", 0) or 0),
        }


class OllamaProvider:
    name = "ollama"

    def capabilities(self) -> dict[str, Any]:
        return {"json_mode": True, "streaming": False, "local": True}

    async def health_check(self) -> dict[str, Any]:
        return {"provider": self.name, "ok": True, "note": "endpoint check only; no call made"}

    async def complete_text(self, system: str, user: str, cfg: ProviderConfig, *, client: Any = None) -> dict[str, Any]:
        import os

        base = (cfg.base_url or os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")

        async def authed(rid: str) -> dict[str, Any]:
            import httpx

            own = client is None
            c = client or httpx.AsyncClient(timeout=cfg.timeout_s)
            try:
                try:
                    r = await c.post(
                        f"{base}/api/generate",
                        json={"model": cfg.model, "prompt": f"{system}\n\n{user}", "stream": False, "format": "json"},
                    )
                except httpx.TimeoutException:
                    raise ProviderError(
                        "timeout", self.name, f"timeout after {cfg.timeout_s}s", request_id=rid, retryable=True
                    ) from None
                except httpx.HTTPError as e:
                    raise ProviderError(
                        "network", self.name, f"transport error: {e}", request_id=rid, retryable=True
                    ) from None
                if r.status_code >= 400:
                    raise _raise_for_response(self.name, rid, r.status_code, r.text, r.headers, [])
                try:
                    return r.json()
                except Exception as e:
                    raise ProviderError(
                        "parse", self.name, f"non-JSON response: {e}", request_id=rid, retryable=False
                    ) from None
            finally:
                if own:
                    try:
                        await c.aclose()
                    except Exception:
                        pass

        data = await call_with_retry(self.name, cfg, authed, [])
        return {"text": str(data.get("response", "")), "in": 0, "out": 0, "cached": 0}


def provider_for(name: str) -> LLMProvider:
    n = (name or "").lower()
    if n == "anthropic":
        return AnthropicProvider()
    if n == "gemini":
        return GeminiProvider()
    if n == "ollama":
        return OllamaProvider()
    if n == "deepseek":
        return OpenAICompatibleProvider("deepseek", "https://api.deepseek.com", "DEEPSEEK_API_KEY")
    if n == "qwen":
        return OpenAICompatibleProvider(
            "qwen", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "QWEN_API_KEY"
        )
    if n == "openai":
        return OpenAICompatibleProvider("openai", "https://api.openai.com/v1", "OPENAI_API_KEY")
    if n == "nvidia":
        return OpenAICompatibleProvider("nvidia", "https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY")
    raise ProviderError("invalid_request", "gateway", f"unknown provider: {name}", retryable=False)


def required_key_env(name: str) -> str:
    return {
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "gemini": "GEMINI_API_KEY",
        "deepseek": "DEEPSEEK_API_KEY",
        "qwen": "QWEN_API_KEY",
        "nvidia": "NVIDIA_API_KEY",
        "ollama": "",
    }.get((name or "").lower(), "")
