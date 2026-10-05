"""ToolGateway single choke point (spec §6.2)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nexus.domain.models import ActionDescriptor, PolicyDecisionType, SecurityContext
from nexus.governance.risk import classify_tool


class ToolGateway:
    def __init__(self, policy_engine: Any, audit_sink: Any = None, provenance: Any = None) -> None:
        self.policy = policy_engine
        self.audit_sink = audit_sink
        self.provenance = provenance
        self._tools: dict[str, tuple[dict[str, Any], Callable[..., Any]]] = {}

    def register(self, name: str, schema: dict[str, Any], fn: Callable[..., Any]) -> None:
        self._tools[name] = (schema, fn)

    async def invoke(self, tool_name: str, args: dict[str, Any], ctx: SecurityContext) -> Any:
        if tool_name not in self._tools:
            raise ValueError(f"unknown tool: {tool_name}")
        schema, fn = self._tools[tool_name]
        # 2. validate args against the registered JSON schema (spec §6.2)
        _validate_args(tool_name, schema, args)
        # 3. classify risk deterministically
        action: ActionDescriptor = classify_tool(tool_name, args)
        # 4. policy evaluate
        decision = self.policy.evaluate(action, ctx)
        # 5. approval interrupt surfaced as exception with details
        if decision.decision == PolicyDecisionType.REQUIRE_APPROVAL:
            await self._audit(ctx, tool_name, action, decision, "REQUIRE_APPROVAL")
            from nexus.core.errors import ApprovalRequired

            raise ApprovalRequired(f"approval required for {tool_name}: {decision.reason_codes}")
        if decision.decision == PolicyDecisionType.DENY:
            await self._audit(ctx, tool_name, action, decision, "DENY")
            from nexus.core.errors import PolicyDenied

            raise PolicyDenied(f"denied {tool_name}: {decision.reason_codes}")
        # 6. execute
        try:
            result = await fn(args, ctx) if _is_async(fn) else fn(args, ctx)
        except Exception:
            await self._audit(ctx, tool_name, action, decision, "ERROR")
            raise
        # 7/8. provenance + audit
        await self._audit(ctx, tool_name, action, decision, "ALLOW")
        return result

    async def _audit(
        self, ctx: SecurityContext, tool: str, action: ActionDescriptor, decision: Any, outcome: str
    ) -> None:
        if self.audit_sink is None:
            return
        try:
            await self.audit_sink(
                workspace_id=ctx.workspace_id,
                actor=ctx.user_id,
                run_id=ctx.run_id,
                tool=tool,
                action_class=action.risk_class.value,
                risk=action.risk_level.value,
                decision=outcome,
                reason_codes=list(decision.reason_codes),
                policy_version=decision.policy_version,
            )
        except Exception:
            pass


def _is_async(fn: Callable[..., Any]) -> bool:
    import inspect

    return inspect.iscoroutinefunction(fn)


_JSON_TYPES: dict[str, type | tuple[type, ...]] = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}


def _validate_args(tool_name: str, schema: dict[str, Any], args: dict[str, Any]) -> None:
    """Minimal JSON-schema validation (required + property types + closed objects).

    No new dependency for a closed, documented subset. Rejects before any risk
    classification or execution, so malformed tool payloads never reach tools.
    """
    if not isinstance(args, dict):
        raise ValueError(f"{tool_name}: args must be an object")
    if not schema:
        return
    for field in schema.get("required", []) or []:
        if field not in args:
            raise ValueError(f"{tool_name}: missing required argument: {field}")
    props = schema.get("properties", {}) or {}
    for name, value in args.items():
        decl = props.get(name)
        if decl is None:
            if schema.get("additionalProperties") is False:
                raise ValueError(f"{tool_name}: unexpected argument: {name}")
            continue
        want = _JSON_TYPES.get(str(decl.get("type", "")))
        want_tuple = (want,) if isinstance(want, type) else (want or ())
        if want_tuple and not isinstance(value, want_tuple):
            raise ValueError(f"{tool_name}: argument {name!r} must be {decl.get('type')}")
        if isinstance(value, bool) and decl.get("type") == "integer":
            raise ValueError(f"{tool_name}: argument {name!r} must be integer, not boolean")
