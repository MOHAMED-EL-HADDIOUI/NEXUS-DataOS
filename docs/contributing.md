# Contributing

Small commits, conventional messages (`feat:`, `fix:`, `docs:`, `test:`).
Every behavior change ships with tests; every non-obvious decision gets an ADR
in `docs/adr/NNNN-title.md` (context/decision/consequences, ≤30 lines).

Gates before push: `make lint typecheck test` in backend, `npm run typecheck`
+ `npm run build` in frontend, `import-linter lint`. Keep AGENTS.md §0 rules:
phase order, scope discipline (§3.2 deferred stays deferred), trust-path rule
(LLM never decides safety/numbers/permissions), mocked LLMs in CI, no secrets,
no invented numbers (metrics only from `docs/results/`), STATUS current.
