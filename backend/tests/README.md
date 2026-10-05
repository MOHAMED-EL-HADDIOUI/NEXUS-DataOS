# Testing

`make test` (backend pytest, `PYTHONPATH=src`), `make lint` (ruff check+format),
`make typecheck` (mypy --strict on sql_safety/governance/domain),
`import-linter lint` (layering), frontend `typecheck`+`build`, `pytest` markers:
unit / integration / agents / security / evals / load.

Conventions: deterministic fixtures, mocked LLM in CI (recorded trajectories,
never wording), hypothesis fuzz for the validator, testcontainers skipped without
docker, Playwright for the few e2e flows, no real emails/sends in tests. Every
fixed bug gets a regression test when practical (`test_round2.py`,
`test_executor.py`, `test_store.py` are examples). Coverage target is failure
modes, not line counts. Nightly `eval-smoke` + `eval-regression` gate (≤3pt drop).
