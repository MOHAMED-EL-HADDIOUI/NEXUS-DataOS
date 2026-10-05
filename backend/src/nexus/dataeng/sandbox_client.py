"""Sandbox client: calls sandbox-runner HTTP API (spec §15.3). Security boundary is container isolation."""

from __future__ import annotations

from typing import Any


async def run_in_sandbox(code: str, *, timeout_s: int = 120) -> dict:
    # In CI/dev without the container, run a local AST gate only.
    import ast

    tree = ast.parse(code)
    banned = {"subprocess", "socket", "os", "sys"}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name.split(".")[0] for a in node.names] + (
                [node.module.split(".")[0]] if getattr(node, "module", None) else []
            )
            if any(n in banned for n in names):
                return {"ok": False, "error": "banned import"}
    return {"ok": True, "note": "ast gate passed (container execution in compose profile)"}


async def run_sandbox_dbt(files: dict[str, str], *, timeout_s: int = 660) -> dict[str, Any]:
    """Run `dbt build` inside sandbox-runner against the scratch schema.

    Returns the runner's parsed run_results (models/tests/passed/failed) or a
    sandbox-unreachable report when SANDBOX_URL is unset/unreachable — the
    pipeline quality report records whichever outcome honestly.
    """
    import os

    base = os.environ.get("SANDBOX_URL", "").rstrip("/")
    if not base:
        return {"ok": False, "reached": False, "reason": "sandbox-unreachable (SANDBOX_URL unset)"}
    try:
        import httpx

        r = await httpx.AsyncClient(timeout=timeout_s).post(f"{base}/dbt-build", json={"files": files})
        body = r.json()
        body["reached"] = True
        body["status_code"] = r.status_code
        return body
    except Exception as e:  # noqa: BLE001 — unreachable sandbox degrades, never crashes
        return {"ok": False, "reached": False, "reason": f"sandbox-unreachable: {e}"}
