"""Built-in ModelGateway: config-driven router (spec §6.3).

Mock in CI (deterministic fixtures); real providers (Anthropic/OpenAI/Ollama)
when keys are present and NEXUS_MOCK_LLM != 1. data_sensitivity=private always
routes to the local tier. Per-run token/cost budgets enforced by RunService.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

import yaml

from nexus.ports import LLMRequest, LLMResponse


def _extract_json(text: str) -> dict[str, Any] | None:
    """First balanced {...} block (reasoning models lead with prose)."""
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    obj = json.loads(text[start : i + 1])
                    return obj if isinstance(obj, dict) else None
                except Exception:
                    return None
    return None


def price_table(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Priced model ids from config, completed with code fallbacks."""
    table = dict(_PRICES_PER_1K)
    table.update((cfg or {}).get("pricing") or {})
    return table


_PRICES_PER_1K: dict[str, float] = {
    "claude-3-5-haiku-latest": 0.0008,
    "claude-3-5-sonnet-latest": 0.003,
    "claude-3-7-sonnet-latest": 0.003,
    "llama3.1:8b": 0.0,
    "gpt-4o-mini": 0.00015,
    "gpt-4o": 0.0025,
    "deepseek-chat": 0.00014,
    "qwen-max": 0.0016,
    "gemini-2.0-flash": 0.0001,
}


class BuiltinModelGateway:
    def __init__(self, config_path: str = "config/models.yaml") -> None:
        try:
            with open(config_path) as f:
                self.cfg = yaml.safe_load(f)
        except FileNotFoundError:
            self.cfg = {"task_routing": {}, "tiers": {}}
        self.calls: list[LLMRequest] = []
        self.last_error: str = ""
        self.strict = os.environ.get("NEXUS_STRICT_LLM", "0") == "1"

    def route(self, req: LLMRequest) -> str:
        if req.data_sensitivity == "private":
            return "local"
        routing = self.cfg.get("task_routing") or {}
        return str(routing.get(req.task_type, self.cfg.get("default_tier", "balanced")))

    def _tier_cfg(self, tier: str) -> dict[str, Any]:
        return dict((self.cfg.get("tiers") or {}).get(tier, {}))

    async def complete(self, req: LLMRequest) -> LLMResponse:
        t0 = time.time()
        self.calls.append(req)
        tier = self.route(req)
        if os.environ.get("NEXUS_MOCK_LLM", "1") == "1":
            return self._mock(req, tier, t0)
        try:
            return await self._real(req, tier, t0)
        except Exception as e:  # noqa: BLE001 — degraded path is explicit, never silent
            from nexus.adapters.model_gateway.providers import ProviderError

            if isinstance(e, ProviderError):
                self.last_error = f"{e.category}:{e.provider}"
            else:
                self.last_error = f"internal:{type(e).__name__}"
            if self.strict:
                raise
            return self._mock(req, tier, t0)

    # -- mock (deterministic fixtures; CI + tests) -------------------------
    def _mock(self, req: LLMRequest, tier: str, t0: float) -> LLMResponse:
        dt = int((time.time() - t0) * 1000)
        return LLMResponse(
            text=f"[mock:{tier}] {req.task_type}",
            parsed=self._mock_structured(req),
            model=f"mock-{tier}",
            tokens_in=10,
            tokens_out=20,
            cost=0.0,
            latency_ms=dt,
            cache_hit=False,
        )

    def _mock_structured(self, req: LLMRequest) -> dict[str, Any]:
        if req.task_type in ("plan", "intent_classify"):
            return {
                "intent": "aggregation",
                "metrics": ["revenue"],
                "dimensions": [],
                "candidate_tables": ["orders"],
                "operations": ["calculate_metric"],
                "ambiguities": [],
                "risk_hint": "read",
            }
        if req.task_type == "sql_generate":
            return {"sql": "SELECT SUM(total_amount) AS revenue FROM orders WHERE status = 'completed' LIMIT 1000"}
        if req.task_type == "repair":
            return {"sql": "SELECT id FROM orders LIMIT 1000"}
        if req.task_type == "explain":
            return {"narrative": "Revenue is {{fact:f1}}.", "used_facts": ["f1"]}
        if req.task_type == "clarify":
            return {"ambiguities": []}
        return {}

    # -- real providers (delegated; no provider logic lives here) --------------
    async def _real(self, req: LLMRequest, tier: str, t0: float) -> LLMResponse:
        from nexus.adapters.model_gateway.providers import ProviderConfig, provider_for

        cfg = self._tier_cfg(tier)
        provider_name = os.environ.get("NEXUS_EVAL_PROVIDER") or str(cfg.get("provider", "anthropic"))
        model = os.environ.get("NEXUS_EVAL_MODEL") or str(cfg.get("model", ""))
        provider = provider_for(provider_name)
        sys, user = self._prompt(req)
        pcfg = ProviderConfig(name=provider_name, model=model, base_url=os.environ.get("NEXUS_EVAL_BASE_URL", ""))
        out = await provider.complete_text(sys, user, pcfg)
        return self._finish(req, model or provider_name, t0, out["text"], out["in"], out["out"], out.get("cached", 0))

    def _prompt(self, req: LLMRequest) -> tuple[str, str]:
        sys = "You are NEXUS DataOS. Always reply with valid JSON only."
        if req.json_schema:
            sys += f" Schema: {json.dumps(req.json_schema)}"
        user = "\n".join(m.get("content", "") for m in req.messages)
        return sys, user

    def _price(self, model: str) -> tuple[float, float, float]:
        """Server-side versioned pricing: config first, code fallback. (in, out, cached) per 1k."""
        p = price_table(self.cfg).get(model)
        if isinstance(p, dict):
            return (float(p.get("in", 0.0)), float(p.get("out", 0.0)), float(p.get("cached", p.get("in", 0.0))))
        if isinstance(p, (int, float)):
            return (float(p), float(p), 0.0)
        return (0.0, 0.0, 0.0)

    def _finish(
        self, req: LLMRequest, model: str, t0: float, text: str, tin: int, tout: int, cached: int = 0
    ) -> LLMResponse:
        parsed: dict[str, Any] | None = None
        try:
            obj = json.loads(text)
            parsed = obj if isinstance(obj, dict) else {"text": text}
        except Exception:
            # Reasoning models lead with prose: extract the first balanced {...} block.
            extracted = _extract_json(text)
            if extracted is not None:
                parsed = extracted
        pin, pout, pcached = self._price(model)
        cost = (tin * pin + tout * pout + cached * pcached) / 1000
        return LLMResponse(
            text=text,
            parsed=parsed,
            model=model,
            tokens_in=tin,
            tokens_out=tout,
            cost=cost,
            latency_ms=int((time.time() - t0) * 1000),
            cache_hit=False,
        )
