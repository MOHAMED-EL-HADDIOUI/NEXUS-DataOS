# Performance

k6 is not installed: no k6 evidence exists or is claimed. Bounded synthetic
evidence (`artifacts/performance/summary.json`): 20 sequential `POST /ask`
in-process, mock LLM → 0.4s wall (~50 rps, 0 errors). This measures routing +
validation + SQLite execution overhead only.

Real latency data comes from the model-backed eval: Nemotron reasoning calls
p50 ≈ 20s / p95 ≈ 183s per LLM call (recorded in the real run artifact) —
use small instruct models for latency-sensitive paths. Per-run latency p50/p95,
tokens, and cost are served live at `GET /metrics` and charted on /dashboard.
Rate limits (429), per-run/per-user budgets, and the EXPLAIN cost gate bound
runaway load; all degrade to `failed_safely`, never 500s (tested).
