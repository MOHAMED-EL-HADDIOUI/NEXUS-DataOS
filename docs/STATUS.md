# NEXUS DataOS — Status

- Current: compose-proven build. 84 tests pass (+2 skipped testcontainers w/o docker),
  ruff/format clean, mypy --strict clean, import-linter layering KEPT,
  frontend `tsc` + `next build` clean, backend + frontend + sandbox images build.
- Eval (mock-LLM floor, 100 golden, 100 measurable): execution **0.70**, behavior **1.0**.
  Measured ablation: semantic-first off → 0.34 (contribution +0.36).
  Baseline `evals/baselines/baseline.json` = 0.70; `make eval-regression` gate passes.
- Live compose proof (this machine): `docker compose up -d` → migrate to
  0002_full_schema → seed materialized (205 orders) → ask "revenue September 2025"
  returns 84548.45 computed on **postgres-demo** (cost gate passed), byte-identical
  to the reference query run in psql. Clarify/deny/PII flows + web UI verified live.
  Stack left running: API :8000, web :3000, PG :5433/:5434, Redis :6379.
- UI/UX pass (ui-ux-pro-max): Data-Dense Dashboard system persisted in
  design-system/nexus-dataos/MASTER.md — token-driven light/dark themes,
  Fira Sans/Code, shared Card/Badge/DataTable/EmptyState/Loading/Alert kit,
  chart rendering with data-table fallbacks, dashboard, login with JWT roles,
  searchable catalog/audit, pipeline stepper. `tsc` + `next build` clean (12 routes).
- Brand pass: vector NEXUS mark (nodes-to-center motif) + wordmark in header,
  hero, login and footer; /icon.svg favicon; site footer on every page; new
  /about page (traceability creed, how-it-works, principles, measured numbers,
  stack); home hero with live stats strip. Rebuilt + verified live.
- Phase-4 acceptance proven live: generate → real `dbt build` in sandbox-runner
  (3 models + 8 data tests green, least-privilege scratch role) → quality report →
  hash-bound approval (different user) → deploy materializes
  nexus_workspace.customer_health_daily (50 rows); deterministic + idempotent re-run.
- Compliance batch: import-linter layering enforced + green (deterministic helpers
  moved to domain per §6.1), `GET /eval/runs/{id}`, async eval endpoint (fixed a real
  asyncio.run crash), prompt golden tests, clarify max-2-rounds, audit hash-chain
  wired, per-user token budgets (config-gated), cache invalidation on catalog/CSV,
  docker-build CI job.
- Next: provider keys + `NEXUS_MOCK_LLM=0 make eval-smoke` for real-LLM numbers;
  mount Hydra/EchoGraph/CacheMind/Aegis repos for Phase-5 adapters.
- Launch video: DONE — brag-output/brag.mp4 (20.0s, real UI + measured numbers only).
- Known issues: TS client hand-written until openapi-typescript CI job;
  public-benchmark subset + k6 need real-LLM/time (documented); REST connector class
  exists, end-to-end ingestion deferred per spec ("Phase 4+ only if time allows").
- Frontend redesign round 2 (2026-10-05, ui-ux-pro-max): full 13-route audit, fresh
  design-system query (brand kept, AI-interaction guidance adopted), MASTER.md
  round-2 decisions. New: PageHeader eyebrows, Meter, chevU/chevD sort, Tabs arrows,
  Dialog trap, numeric sort, ink contrast tokens, aurora background, bento home,
  pipeline stepper, risk-accent approvals, search wrappers, login role quick-pick,
  about sr-only h1. Fixed compose web mount (./frontend:/app + anon volumes) and
  rebuilt stale image. QA: tsc + next build clean (14 routes), console-error sweep
  clean (only intentional /runs/abc123 404s), dark+light+mobile screenshots reviewed,
  backend 123 passed/2 skipped. No backend changes.
- Frontend redesign round 3 (2026-10-05, frontend-design skill): animated pipeline-flow
  background on all pages (global root-layout layer, dash-offset curves, reduced-motion
  safe) + hero typewriter moment; de-template pass (sentence-case kickers, no "→" links,
  entrance motion only on async/on-action content). tsc + build clean, console clean,
  dark/light/mobile screenshot-reviewed.
