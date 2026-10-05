# Testing strategy

See `backend/tests/README.md` for commands. Layers: unit (domain rules), property
(hypothesis validator fuzz), integration (testcontainers PG+Redis, connectors,
executor, RBAC), agents (recorded trajectories), security (§17.2 full),
contracts (one suite per port, run against every adapter), eval (real LLM, not in
PR CI), e2e Playwright (ask/clarify/approve), load (Phase 6). CI: lint →
typecheck → unit+integration+security+agent (mocked) → import-linter → frontend
→ docker build; nightly eval-smoke with the regression gate.
