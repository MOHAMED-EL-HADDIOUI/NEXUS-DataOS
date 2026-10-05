# Continuation Baseline — verified state before hardening iteration

Date: 2026-10-03. Method: direct inspection + full gate run. No assumptions from prior messages.

## Validation results (all green)

| Gate | Result | Evidence |
|---|---|---|
| pytest | 84 passed, 2 skipped (testcontainers need docker) | `backend/`, PYTHONPATH=src |
| ruff check + format | clean, 90 files | same |
| mypy --strict (sql_safety, governance, domain) | clean, 18 files | same |
| import-linter | layering KEPT, 1 contract | `import-linter lint` (v2 CLI; legacy alias is broken upstream) |
| frontend tsc | clean | `frontend/` |
| docker compose config | valid | repo root |
| live stack | 6/6 containers Up (api, web, meta, demo, redis, sandbox) | `docker ps` |
| eval smoke (5 cases, mock) | exec 0.80, behavior 1.00 | eval runner |
| recorded floor | exec 0.70 / behavior 1.00, 100 cases | `evals/baselines/baseline.json` |

## Credentials present in this environment (not in repo)

- OPENAI_API_KEY: SET → real-LLM validation possible (OpenAI only)
- ANTHROPIC/GEMINI/DEEPSEEK: absent → those paths must fail gracefully

## Module inventory (what exists, to extend not rewrite)

- `adapters/model_gateway/builtin.py`: router + mock fixtures + Anthropic/OpenAI/Ollama
  inline; NO Gemini/DeepSeek/Qwen; provider logic inline (leaks by structure);
  any-exception→mock fallback hides real failures.
- `evals/runner.py`: load/score/run/ablation/regression; scores execution+behavior+
  verifier/schema/metric; writes `docs/results/*.json`; sync+async variants.
- `adapters/ecosystem.py` (assumed): Phase-5 fallback adapters — verify before touching.
- `services/run_service.py`: budgets per-run, tokens/cost accumulation, usage().
- `governance/`: risk/policy/pii/approvals/audit(+hash chain)/tool_gateway.
- `observability/tracing.py`: OTel init + span helper.
- `config/models.yaml`: tiers + routing + budgets; NO per-model pricing table.
- `docs/`: architecture, threat-model, STATUS, benchmark, adr/, results/.

## Known gaps to close this iteration (spec-ordered)

1. Provider abstraction (6 providers, retry/backoff, structured errors, cost) — new code.
2. Eval dimensions + reports + `docs/evaluation.md` — extend runner/scorers.
3. Adapter hardening (capability/health/timeout/typed errors/version/contract tests).
4. REST ingestion e2e — verify RestConnector state first.
5. Security review + `docs/security.md` (test-backed controls only).
6. FinOps: versioned pricing, cached-token accounting, budget states, tests.
7. Docs system expansion + release files + `docs/demo.md` + `FINAL_STATUS.md`.
8. Frontend: targeted only (no rebuild without reason).

## Out of scope (unchanged)

- §3.2 deferred items; invented external APIs; fabricated numbers; real-LLM runs
  for providers without keys; k6 rig (Python equivalent exists); Helm.
