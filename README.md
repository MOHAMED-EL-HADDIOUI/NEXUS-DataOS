# NEXUS DataOS

Governed Multi-Agent Data Engineering & Intelligence Platform. Authoritative spec: `NEXUS_DataOS_Final_Spec.md` (v1.0).

> Every answer NEXUS gives must be traceable: here is the answer, how it was calculated, where the data came from, what the agents did, and why the system was allowed to do it.

## Quickstart

```bash
cp .env.example .env
docker compose up -d --build
make migrate && make seed
# UI: http://localhost:3000/ask  API: http://localhost:8000/health
```

Demo logins: `admin@nexus.local/admin`, `engineer@nexus.local/engineer`, `analyst@nexus.local/analyst`, `viewer@nexus.local/viewer`.

## 🎬 NEXUS DataOS in Action

[Watch the launch video](brag-output/brag.mp4)

NEXUS DataOS is an AI-native data platform connecting
enterprise data infrastructure with intelligent agents,
retrieval, analytics, and governed workflows.

What the video shows is real: a live question answered against Postgres
("Revenue is 84548.45."), the agent execution trace, hash-bound approvals,
cost dashboards, and pipeline generation — all from this repository.

## Headline flows

- Ask in natural language → validated SQL + chart + verified explanation + lineage (`/ask`, `/runs/[id]`).
- Approvals are hash-bound; audit is append-only with policy_version.
- Pipeline generation (dbt + Dagster) with sandbox tests, quality report, approval, idempotent deploy.
- Eval harness with golden set + ablation + CI regression gate. Results land in `docs/results/`.

## Benchmark / ablation

Latest mock-LLM full golden (100 cases, all measurable): execution
accuracy **0.70**, behavior accuracy **1.0** (statuses incl. 11 denied,
8 clarify, 1 failed_safely, 1 approval). Measured ablation
(`docs/results/ablation.md`): disabling the semantic-first path drops
execution to **0.34** — marginal contribution **+0.36**. Real-LLM run
(Nemotron 3.5 Lightning 30B, 100 cases): **0.68 / 1.00**, cost unpriced.
Baseline: `evals/baselines/baseline.json`. Set provider keys +
`NEXUS_MOCK_LLM=0` and run `make eval-smoke` for more real-LLM numbers;
files land in `docs/results/`.

## Honest limitations

- Demo execution is Postgres-primary with EXPLAIN cost gate when `NEXUS_DEMO_DSN`
  is reachable (proven live), SQLite fallback otherwise; SQL safety pipeline is
  fully enforced on both paths.
- Cache freshness is approximate (TTL + semantic/schema versions + event
  invalidation on catalog/CSV/REST changes; no watermark polling).
- Frontend uses a hand-written typed client (`lib/api.ts`); generate from OpenAPI
  before production use.
- Kubernetes/Helm intentionally deferred (spec §3.2).

## Layout

See `docs/architecture.md`, `docs/threat-model.md`, `docs/STATUS.md`, `demo/scenarios.md`.
