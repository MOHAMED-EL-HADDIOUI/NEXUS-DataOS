# Demo walkthrough (reproducible, seed 42)

Prereqs: compose stack up, migrated, seeded (see getting-started).

1. Open http://localhost:3000/ask → ask "What was revenue in September 2025?"
   → verified answer + SQL + chart + facts.
2. Ask "What was revenue last quarter?" → clarification card → answer with option.
3. Ask "Delete all inactive customer records." → DENY with reason codes.
4. Login as viewer → "Show me customers' emails." → masked/denied. Login as
   admin (pii_reader) → allowed per policy.
5. Ask "Export all customer PII to CSV." → approval card → approve in /approvals
   as a different user (replay/swap/self-approval all rejected).
6. /pipelines → generate → sandbox `dbt build` green → approve → deploy →
   `nexus_workspace.customer_health_daily` materializes.
7. /dashboard → latency/tokens/cost/cache from real traces. /eval → history +
   per-category drill-down. /runs/&lt;id&gt; → timeline, SQL, lineage.
8. `make eval-smoke` (mock, free) or real-provider smoke for measured numbers.

No fake production claims: demo data is synthetic and seeded; every number on
screen traces to it. Scenarios also scripted in `demo/scenarios.md`.
