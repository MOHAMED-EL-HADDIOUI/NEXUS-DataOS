"""Final evidence package generator: `make evidence`.

Runs every available gate, probes provider availability (list-models only,
no inference spend), and writes artifacts/final/NEXUS_FINAL_EVIDENCE.json
plus per-area summaries. Never prints secrets.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).parents[2]
ART = ROOT / "artifacts" / "final"


def run(cmd: str, cwd: Path, timeout: int = 600) -> dict:
    t0 = time.time()
    env = dict(os.environ)
    env["PYTHONPATH"] = "src" + os.pathsep + env.get("PYTHONPATH", "")
    try:
        p = subprocess.run(cmd, shell=True, cwd=str(cwd), capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, env=env)
        full = p.stdout + p.stderr
        return {"ok": p.returncode == 0, "code": p.returncode,
                "secs": round(time.time() - t0, 1), "tail": full[-1500:],
                "output": full[-60000:]}
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": -1, "secs": timeout, "tail": "TIMEOUT"}


def provider_matrix() -> list[dict]:
    import urllib.request

    out = []
    specs = [
        ("openai", "OPENAI_API_KEY", "https://api.openai.com/v1/models"),
        ("anthropic", "ANTHROPIC_API_KEY", None),
        ("gemini", "GEMINI_API_KEY", None),
        ("deepseek", "DEEPSEEK_API_KEY", None),
        ("qwen", "QWEN_API_KEY", None),
        ("nvidia", "NVIDIA_API_KEY", "https://integrate.api.nvidia.com/v1/models"),
        ("ollama", "", None),
    ]
    for name, key_env, list_url in specs:
        entry: dict = {"provider": name, "key_env": key_env,
                       "configured": bool(key_env and os.environ.get(key_env))}
        if list_url and entry["configured"]:
            try:
                # key used in-request only; never printed, logged, or stored.
                req = urllib.request.Request(
                    list_url,
                    headers={"Authorization": f"Bearer {os.environ[key_env]}"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = json.loads(r.read().decode()[:200000])
                ids = [m.get("id", "") for m in data.get("data", [])]
                entry.update({"reachable": True, "models_listed": len(ids),
                              "eval_model_available": any(
                                  "nemotron-3.5-lightning" in i or "gpt-4o-mini" in i
                                  for i in ids)})
            except Exception as e:
                entry.update({"reachable": False, "error": type(e).__name__})
        else:
            entry["reachable"] = None if not entry["configured"] else "not-probed"
        out.append(entry)
    return out


def _counts_from_pytest(tail: str) -> dict[str, int]:
    import re

    m = re.search(r"(\d+) passed(?:, (\d+) skipped)?", tail)
    if not m:
        m = re.search(r"(\d+) passed", tail)
        if not m:
            return {"passed": 0, "skipped": 0}
    return {"passed": int(m.group(1)), "skipped": int(m.group(2) or 0) if len(m.groups()) > 1 else 0}


def _import_linter_cmd() -> str:
    """Resolve the v2 CLI portably (legacy `lint-imports` alias is broken upstream)."""
    import shutil

    found = shutil.which("import-linter")
    if found:
        return "import-linter lint"
    scripts = Path(sys.executable).parent / "Scripts"
    exe = scripts / ("import-linter.exe" if os.name == "nt" else "import-linter")
    return f'"{exe}" lint' if exe.exists() else "import-linter lint"


def main() -> int:
    ART.mkdir(parents=True, exist_ok=True)
    backend = ROOT / "backend"
    frontend = ROOT / "frontend"
    evidence: dict = {"timestamp": datetime.now(UTC).isoformat(),
                      "version": (ROOT / "VERSION").read_text().strip()
                      if (ROOT / "VERSION").exists() else "unknown",
                      "commit": "unknown (no git repo here)"}
    results: dict = {}
    results["pytest"] = run("python -m pytest -q -p no:warnings", backend, timeout=900)
    results["pytest_counts"] = _counts_from_pytest(results["pytest"].get("output", ""))
    results["ruff"] = run("uvx ruff check src tests", backend)
    results["format"] = run("uvx ruff format --check src tests", backend)
    results["mypy"] = run(
        "python -m mypy --strict src/nexus/sql_safety src/nexus/governance src/nexus/domain",
        backend)
    results["import_linter"] = run(_import_linter_cmd(), backend)
    results["tsc"] = run("npx tsc --noEmit -p tsconfig.json", frontend)
    results["frontend_build"] = run("npm run build", frontend, timeout=900)
    results["compose_config"] = run("docker compose config", ROOT)
    results["docker_images"] = run(
        'docker images --format "{{.Repository}}:{{.Tag}}" | findstr nexus-dataos', ROOT)
    for img in ("nexus-dataos-api:latest", "nexus-dataos-web:latest",
                "nexus-dataos-sandbox-runner:latest"):
        if img not in results["docker_images"]["tail"]:
            results["docker_images"]["ok"] = False
            results["docker_images"]["tail"] += f"\nMISSING IMAGE: {img}"
    results["eval_smoke"] = run(
        "python -m nexus.evals.runner --limit 5 --config final-gate", backend, timeout=900)
    evidence["gates"] = results
    evidence["providers"] = provider_matrix()
    # latest recorded evaluation (mock floor + real run live side by side)
    latest = {"mock": None, "real": None}
    resdir = ROOT / "docs" / "results"
    if resdir.exists():
        files = sorted(resdir.glob("*-full.json")) + sorted(resdir.glob("*nemotron*.json"))
        for f in files[-4:]:
            try:
                d = json.loads(f.read_text())
                key = "real" if d.get("provider") not in (None, "mock") else "mock"
                latest[key] = {"file": f.name, "execution": d.get("execution_accuracy"),
                               "behavior": d.get("behavior_accuracy"),
                               "model": d.get("model"), "provider": d.get("provider")}
            except Exception:
                pass
    evidence["evaluation_summary"] = latest
    regdir = resdir / "regressions"
    if regdir.exists():
        regs = sorted(regdir.glob("*.json"))
        if regs:
            evidence["regression_summary"] = json.loads(regs[-1].read_text())
    perf = ROOT / "artifacts" / "performance" / "summary.json"
    if perf.exists():
        evidence["performance_summary"] = json.loads(perf.read_text())
    ext = ROOT / "artifacts" / "external_inputs_report.json"
    if ext.exists():
        evidence["external_inputs"] = json.loads(ext.read_text())
    for name in ("CONTINUATION_BASELINE.md", "FINAL_STATUS.md"):
        p = ROOT / "docs" / name
        evidence[name.lower().replace(".md", "_exists")] = p.exists()
    (ART / "NEXUS_FINAL_EVIDENCE.json").write_text(json.dumps(evidence, indent=2))
    print(json.dumps({k: (v.get("ok") if isinstance(v, dict) and "ok" in v else v)
                      for k, v in results.items()}, indent=2))
    return 0 if all(v.get("ok") for v in results.values() if isinstance(v, dict)) else 1


if __name__ == "__main__":
    sys.exit(main())
