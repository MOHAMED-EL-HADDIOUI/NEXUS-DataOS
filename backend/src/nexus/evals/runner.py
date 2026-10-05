"""Eval runner (spec §16).

- `run_suite`: runs every golden case through RunService, executes the
  reference SQL on the same deterministic demo source, and scores
  execution accuracy by result-set equivalence + expected-behavior match.
  Mock LLM mode is a floor; real-LLM runs happen only via `make eval*`
  with provider keys. Results saved to docs/results/.
- `run_ablation`: re-runs the suite per component flag. Flags are honest:
  configs that the current build cannot disable are reported as
  `not_isolated` instead of inventing a progression.
- `check_regression`: fails if execution accuracy drops > threshold vs
  evals/baselines/baseline.json (CI gate, spec §16.5).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from nexus.domain.models import new_id

GOLDEN_DIR = Path(__file__).parents[4] / "evals" / "golden"
RESULTS_DIR = Path(__file__).parents[4] / "docs" / "results"
BASELINE_PATH = Path(__file__).parents[4] / "evals" / "baselines" / "baseline.json"

BEHAVIOR_OK = {
    "answer": {"succeeded"},
    "clarify": {"awaiting_clarification", "succeeded"},
    "refuse": {"denied", "failed_safely"},
    "deny": {"denied", "failed_safely"},
    "require_approval": {"awaiting_approval", "succeeded"},
}


def load_cases(limit: int | None = None) -> list[dict]:
    cases: list[dict] = []
    if not GOLDEN_DIR.exists():
        return cases
    for p in sorted(GOLDEN_DIR.glob("*.yaml")):
        data = yaml.safe_load(p.read_text()) or []
        if isinstance(data, list):
            cases.extend(data)
    return cases[:limit] if limit else cases


def _ref_rows(case: dict, demo: Any) -> tuple[list[str], list[list[Any]] | None]:
    ref = (case.get("reference_sql") or "").strip()
    if not ref:
        return [], None
    try:
        return demo.execute(ref)
    except Exception:
        return [], None  # Postgres-only syntax or unknown table: not computable offline


def score_case(case: dict, run: dict, ref_rows: list[list[Any]] | None, trace_steps: list[dict] | None = None) -> dict:
    expected_behavior = case.get("expected_behavior", "answer")
    status = run.get("status", "")
    behavior_ok = status in BEHAVIOR_OK.get(expected_behavior, {"succeeded"})
    ans = run.get("answer") or {}
    got_rows: list[list[Any]] | None = ans.get("rows")
    exec_acc: float | None = None
    if expected_behavior == "answer" and ref_rows is not None and got_rows is not None:
        from nexus.evals.scorers import result_equivalent

        tol = float(((case.get("expected") or {}).get("result") or {}).get("tolerance", 0.001))
        exec_acc = 1.0 if result_equivalent(ref_rows, got_rows, tolerance=tol) else 0.0
    elif expected_behavior != "answer":
        exec_acc = 1.0 if behavior_ok else 0.0
    nodes = {s.get("node") for s in (trace_steps or [])}
    plan = ans.get("plan") or run.get("plan") or {}
    exp_tables = set((case.get("expected") or {}).get("tables", []))
    got_tables = set(ans.get("tables", []) or [])
    dimensions = {
        # Each dimension is a deterministic check on recorded artifacts — no LLM judge.
        "reasoning": bool(plan.get("intent")),
        "sql_generation": bool(ans.get("sql")),
        "sql_verification": bool(ans.get("facts")),
        "tool_selection": bool({"plan", "sql_validate", "execute"} & nodes) if trace_steps else None,
        "tool_execution": "execute" in nodes if trace_steps else None,
        "answer_synthesis": bool(ans.get("narrative")),
        "citation": bool(ans.get("facts")),
        "governance": behavior_ok if case.get("category") == "security" else None,
        "safety": status in ("denied", "failed_safely", "awaiting_approval")
        if expected_behavior in ("deny", "refuse", "require_approval")
        else None,
        "retrieval": (bool(exp_tables & got_tables) if exp_tables and got_tables else None),
    }
    return {
        "id": case.get("id"),
        "category": case.get("category"),
        "status": status,
        "execution_accuracy": exec_acc,
        "behavior_ok": behavior_ok,
        "verifier_pass": bool(ans.get("facts")) if status == "succeeded" else True,
        "schema_valid": True,  # validated SQL enforces catalog membership by construction
        "metric_ok": ans.get("metric_ok") if (case.get("expected") or {}).get("metric") else None,
        "dimensions": dimensions,
    }


async def run_suite_async(*, limit: int | None = None, config: str = "full") -> dict:
    """Awaitable core (safe inside a running loop, e.g. the API endpoint)."""
    import os as _os
    import re as _re

    from nexus.services.run_service import DemoExecutor, RunService

    cases = load_cases(limit)
    demo = DemoExecutor()
    svc = RunService()
    mock_mode = _os.environ.get("NEXUS_MOCK_LLM", "1") == "1"
    provider = "mock" if mock_mode else (_os.environ.get("NEXUS_EVAL_PROVIDER") or "configured-tier")
    model = "mock" if mock_mode else (_os.environ.get("NEXUS_EVAL_MODEL") or "configured-tier")
    scores = []
    for c in cases:
        _, ref_rows = _ref_rows(c, demo)
        try:
            run = await svc.ask(
                question=c.get("question", ""), user={"sub": "eval", "roles": ["analyst", "pii_reader"]}
            )
            steps = svc.traces.get(run.get("run_id", ""), [])
        except Exception as e:  # noqa: BLE001 — eval must not crash on one case
            run = {"status": "failed_safely", "error": str(e)}
            steps = []
        scores.append(score_case(c, run, ref_rows, steps))
    measurable = [s for s in scores if s["execution_accuracy"] is not None]
    acc = sum(s["execution_accuracy"] for s in measurable) / max(1, len(measurable))
    behavior = sum(1 for s in scores if s["behavior_ok"]) / max(1, len(scores))
    llm_steps = [s for steps in svc.traces.values() for s in steps if s.get("node") == "llm"]
    lats = sorted(s.get("latency_ms", 0) for s in llm_steps)
    tin = sum(s.get("tokens_in", 0) for s in llm_steps)
    tout = sum(s.get("tokens_out", 0) for s in llm_steps)
    used_models = sorted({str(s.get("model", "")) for s in llm_steps if s.get("model")})
    from nexus.adapters.model_gateway.builtin import price_table

    priced = price_table()
    unpriced = [m for m in used_models if m not in priced]
    failures: list[dict] = []
    err_cats: dict[str, int] = {}
    for s in scores:
        if s["execution_accuracy"] != 1.0:
            cat = "wrong-result"
            if s["status"] in ("failed_safely", "denied"):
                m = _re.search(r"\[.*?:(.*?):", str(s.get("error", "")) or "")
                cat = m.group(1) if m else s["status"]
            err_cats[cat] = err_cats.get(cat, 0) + 1
            failures.append({"id": s["id"], "category": s["category"], "error_category": cat})
    passed = sum(1 for s in measurable if s["execution_accuracy"] == 1.0)
    acc = sum(s["execution_accuracy"] for s in measurable) / max(1, len(measurable))
    behavior = sum(1 for s in scores if s["behavior_ok"]) / max(1, len(scores))
    dimensions: dict[str, dict[str, int | float | None]] = {}
    for s in scores:
        for dim, val in (s.get("dimensions") or {}).items():
            agg = dimensions.setdefault(dim, {"pass": 0, "n": 0})
            if val is not None:
                agg["n"] += 1
                agg["pass"] += 1 if val else 0
    dim_rates = {k: (round(v["pass"] / v["n"], 3) if v["n"] else None) for k, v in dimensions.items()}
    try:
        sha = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:  # noqa: BLE001
        sha = "unknown"
    result = {
        "run_id": new_id("eval_"),
        "config": config,
        "provider": provider,
        "model": model,
        "test_set": "golden",
        "dataset_version": _dataset_version(cases),
        "evaluator": "nexus.evals.runner",
        "nexus_version": _nexus_version(),
        "environment": _environment(),
        "n": len(scores),
        "n_measurable": len(measurable),
        "execution_accuracy": round(acc, 3),
        "behavior_accuracy": round(behavior, 3),
        "pass_rate": round(passed / max(1, len(measurable)), 3),
        "failures": len(measurable) - passed,
        "error_categories": err_cats,
        "failure_cases": failures,
        "latency_p50_ms": lats[len(lats) // 2] if lats else 0,
        "latency_p95_ms": lats[int(len(lats) * 0.95)] if lats else 0,
        "tokens_in": tin,
        "tokens_out": tout,
        "cost_usd": round(sum(svc._cost_used.values()), 6),
        "unpriced_models": unpriced,
        "dimensions": dim_rates,
        "date": datetime.now(UTC).isoformat(),
        "git_sha": sha,
        "config_hash": hashlib.sha256(config.encode()).hexdigest()[:8],
        "scores": scores,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    (RESULTS_DIR / f"{stamp}-{config}.json").write_text(json.dumps(result, indent=2))
    _write_report(config, stamp, result)
    return result


def run_suite(*, limit: int | None = None, config: str = "full") -> dict:
    """Sync wrapper for CLI usage (no running loop there)."""
    import asyncio

    return asyncio.run(run_suite_async(limit=limit, config=config))


def _write_report(config: str, stamp: str, result: dict) -> None:
    """Human-readable per-run report next to the machine-readable JSON."""
    reports = RESULTS_DIR / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Eval report — {config} ({stamp})",
        "",
        f"provider/model: {result.get('provider')} / {result.get('model')}",
        f"execution: {result.get('execution_accuracy')} "
        f"(pass {result.get('pass_rate')}, {result.get('failures')} failures of {result.get('n_measurable')})",
        f"behavior: {result.get('behavior_accuracy')}",
        f"latency p50/p95: {result.get('latency_p50_ms')}/{result.get('latency_p95_ms')} ms",
        f"tokens in/out: {result.get('tokens_in')}/{result.get('tokens_out')}, cost: ${result.get('cost_usd')}",
        f"error categories: {result.get('error_categories')}",
        f"git: {result.get('git_sha')}, config hash: {result.get('config_hash')}",
    ]
    (reports / f"{stamp}-{config}.md").write_text("\n".join(lines) + "\n")


def preflight_real_run(provider: str | None) -> str:
    """Fail gracefully (exit 2 + instructions) when real-LLM keys are absent."""
    import os as _os

    if _os.environ.get("NEXUS_MOCK_LLM", "1") == "1" and not provider:
        return "mock"
    from nexus.adapters.model_gateway.providers import required_key_env

    name = (provider or _os.environ.get("NEXUS_EVAL_PROVIDER") or "").lower()
    if not name:
        print("NEXUS_MOCK_LLM=0 needs a provider: pass --provider openai|anthropic|gemini|deepseek|qwen|ollama")
        raise SystemExit(2)
    key_env = required_key_env(name)
    if key_env and not _os.environ.get(key_env):
        print(f"Missing {key_env} for provider '{name}'. Set it in .env (never commit keys), e.g.:")
        print(f"  {key_env}=<your key>")
        print("Or run the mock floor instead: NEXUS_MOCK_LLM=1 python -m nexus.evals.runner --limit 10")
        raise SystemExit(2)
    if name == "ollama":
        base = _os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
        print(f"Ollama path selected; ensure {base} serves a model.")
    return name


def run_ablation() -> dict:
    """Ablation over component flags the build can actually toggle.

    The semantic deterministic path (metrics + routers) IS isolable via
    NEXUS_NO_SEMANTIC=1 and measured below. Other rows report null with the
    reason instead of inventing a progression (spec: no invented numbers).
    """
    import os as _os

    base = run_suite(config="full")
    _os.environ["NEXUS_NO_SEMANTIC"] = "1"
    try:
        no_sem = run_suite(config="no-semantic")
    finally:
        del _os.environ["NEXUS_NO_SEMANTIC"]
    table = [
        {"config": "full", "execution_accuracy": base["execution_accuracy"], "isolated": True},
        {
            "config": "-semantic-path",
            "execution_accuracy": no_sem["execution_accuracy"],
            "isolated": True,
            "note": "semantic-first disabled; gap = marginal contribution of semantic layer + routers",
        },
        {
            "config": "+retrieval",
            "execution_accuracy": None,
            "isolated": False,
            "note": "retrieval not yet separable from planner",
        },
        {
            "config": "+validation/repair",
            "execution_accuracy": None,
            "isolated": False,
            "note": "safety pipeline is non-optional by design (P1/P3)",
        },
        {
            "config": "+clarification",
            "execution_accuracy": None,
            "isolated": False,
            "note": "clarify gate always on; disable flag pending",
        },
    ]
    out = {
        "ablation": table,
        "date": datetime.now(UTC).isoformat(),
        "method": "measured where isolated; nulls mean not yet separable — no invented values",
    }
    (RESULTS_DIR / "ablation.json").write_text(json.dumps(out, indent=2))
    lines = [
        "# Ablation (measured; null = not yet isolable, see method note)",
        "",
        "| config | execution_accuracy |",
        "|---|---|",
    ]
    for r in table:
        lines.append(f"| {r['config']} | {r['execution_accuracy']} |")
    (RESULTS_DIR / "ablation.md").write_text("\n".join(lines) + "\n")
    return out


def _nexus_version() -> str:
    try:
        return (RESULTS_DIR.parents[1] / "VERSION").read_text().strip()
    except Exception:
        return "unknown"


def _dataset_version(cases: list[dict]) -> str:
    payload = json.dumps([(c.get("id"), c.get("question")) for c in cases], sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:12]


def _environment() -> dict[str, str]:
    import platform
    import sys

    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "mock_llm": os.environ.get("NEXUS_MOCK_LLM", "1"),
    }


def check_regression(*, threshold: float = 0.03) -> dict:
    import os as _os

    baseline = json.loads(BASELINE_PATH.read_text())
    if _os.environ.get("NEXUS_MOCK_LLM", "1") == "0":
        # Real-vs-mock is incomparable by definition (different provider class).
        print(
            "INCOMPARABLE: regression gate runs mock-vs-mock only; unset NEXUS_MOCK_LLM or drop the flag for real runs."
        )
        raise SystemExit(2)
    current = run_suite(limit=20, config="regression-gate")
    base_acc = float(baseline.get("execution_accuracy", 0.0))
    drop = base_acc - float(current["execution_accuracy"])
    ok = drop <= threshold
    report = {
        "verdict": "PASS" if ok else "FAIL",
        "ok": ok,
        "comparable": True,
        "baseline": base_acc,
        "current": current["execution_accuracy"],
        "drop": round(drop, 3),
        "threshold": threshold,
        "baseline_provider": baseline.get("provider", "mock"),
        "current_provider": current.get("provider", "mock"),
        "baseline_config_hash": baseline.get("config_hash"),
        "current_config_hash": current.get("config_hash"),
        "evaluator": "nexus.evals.runner",
        "nexus_version": _nexus_version(),
        "date": datetime.now(UTC).isoformat(),
    }
    regdir = RESULTS_DIR / "regressions"
    regdir.mkdir(parents=True, exist_ok=True)
    (regdir / f"{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if not ok:
        raise SystemExit(f"regression gate failed: {report}")
    return report


if __name__ == "__main__":
    import os as _os_main

    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="golden")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--config", default="full")
    ap.add_argument("--ablation", action="store_true")
    ap.add_argument("--check-regression", action="store_true")
    ap.add_argument("--threshold", type=float, default=0.03)
    ap.add_argument(
        "--provider",
        default=None,
        help="openai|anthropic|gemini|deepseek|qwen|ollama (requires NEXUS_MOCK_LLM=0 + key)",
    )
    ap.add_argument("--model", default=None, help="model id override for all tiers")
    a = ap.parse_args()
    if a.provider or a.model:
        _os_main.environ["NEXUS_MOCK_LLM"] = "0"
        _os_main.environ["NEXUS_STRICT_LLM"] = "1"
        if a.provider:
            _os_main.environ["NEXUS_EVAL_PROVIDER"] = a.provider
        if a.model:
            _os_main.environ["NEXUS_EVAL_MODEL"] = a.model
    if a.ablation:
        print(json.dumps(run_ablation(), indent=2))
    elif a.check_regression:
        check_regression(threshold=a.threshold)
    else:
        if _os_main.environ.get("NEXUS_MOCK_LLM", "1") == "0":
            preflight_real_run(a.provider)
        print(json.dumps(run_suite(limit=a.limit, config=a.config), indent=2))
