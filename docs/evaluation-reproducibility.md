# Evaluation reproducibility

Exact reproduction of any recorded run.

## Required inputs

- Git commit (`git_sha` in artifact; this workspace is unversioned → `unknown`,
  record the `docs/results` file hash instead).
- `config/models.yaml` hash (`config_hash` in artifact).
- Dataset: `evals/golden/*.yaml` (100 cases; count via `n`).
- Env: `NEXUS_MOCK_LLM`, `NEXUS_EVAL_PROVIDER`, `NEXUS_EVAL_MODEL`,
  `NEXUS_EVAL_BASE_URL`, `NEXUS_STRICT_LLM`, `NEXUS_NO_SEMANTIC`.
- NEXUS `VERSION` file + evaluator = `backend/src/nexus/evals/runner.py`
  (no separate evaluator version; runner changes invalidate comparisons).

## Reproduce

```bash
cd backend
NEXUS_MOCK_LLM=1 python -m nexus.evals.runner --limit 10   # free, deterministic
NEXUS_MOCK_LLM=0 NEXUS_STRICT_LLM=1 python -m nexus.evals.runner \
  --provider nvidia --model nvidia/nemotron-3.5-lightning-30b-a3b \
  --limit 10 --config my-run                               # real, billed
```

## Compatibility rules (regression gate)

Comparisons are valid only for identical: dataset file set, dimension
definitions, config hash, and provider class (mock vs real never compared —
`check_regression` runs mock-vs-mock). Violations mark the comparison
`incomparable`; the gate refuses instead of producing a misleading PASS/FAIL.

## Known variance

- Mock path: fully deterministic (fixtures + seeded demo data).
- Real path: model sampling varies run to run; reasoning models add
  latency variance (observed p95 ≈ 180s) and ~20x output tokens. Compare
  medians across runs, never single runs, and keep `unpriced_models` in mind
  (cost 0.0 there means unknown, not free).
