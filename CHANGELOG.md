# Changelog

## Unreleased — frontend redesign round 2

- Full 13-route redesign (ui-ux-pro-max): section kickers, Meter bars, bento home,
  pipeline stepper, risk-accent approvals, icon-inside search, login role quick-pick.
- Accessibility: ink contrast tokens, Tabs arrow keys, Dialog focus trap, staged
  SSE skeletons with aria-busy, styled disclosures, sr-only about h1.
- Fix: compose web volume now serves live repo code (`./frontend:/app`); rebuilt
  stale web image. No backend or API changes.

## 1.0.0 — 2026-10-03

- Governed NL→SQL: semantic-first generation, sqlglot safety pipeline, EXPLAIN
  cost gate, read-only execution, claim verifier, provenance + lineage.
- Governance: RBAC, PII masking, risk/policy engine, hash-bound approvals,
  append-only hash-chained audit, per-run/per-user token + cost/call budgets.
- Data engineering: dbt project generation with schema tests, real `dbt build`
  in sandbox-runner (least-privilege scratch), quality report, approval-gated
  deploy materializing `nexus_workspace`.
- Evaluation: 100 golden cases, execution/behavior scoring, measured ablation
  (+0.36 semantic), regression gate; 6-provider LLM abstraction with retry/
  backoff, structured errors, versioned pricing; REST ingestion with SSRF guard.
- Platform: compose stack (api/web/meta/demo/redis/sandbox), Alembic migrations,
  JWT auth, SSE progress, cost/latency dashboard, 20s launch video.
- Mock-LLM floor: 0.70 execution / 1.00 behavior. Real LLM (Nemotron 3.5
  Lightning 30B, 100 cases): 0.68 / 1.00.
