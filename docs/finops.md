# FinOps

Pricing is server-side and versioned in `config/models.yaml` (`pricing:` per-1k
in/out/cached); code fallbacks exist but config wins (tested). Usage captures
prompt/completion/cached tokens per LLM call (trace steps), summed per run.

Budgets (all enforced, all `failed_safely` on breach — never 500s):
per-run tokens, per-run cost, per-run call count, per-user tokens (config-gated).
States: OK (<80%) · WARNING (80–100%) · LIMIT (at cap) · EXCEEDED (breach raised).
`RunService.budget_state(run_id)` reports it; `/metrics` aggregates spend.

Rules: change prices only with FinOps review + rerun the eval gate (cost fields
change); unpriced models report `unpriced_models` with cost 0.0 rather than
guessing. UI shows totals without secrets (no keys, no prompts).
