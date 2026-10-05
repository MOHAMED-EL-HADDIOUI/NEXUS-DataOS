# Demo scenarios (spec §22) — each must work end-to-end

1. "Why did revenue change in September?" → multi-step analysis, chart, evidence.
   POST /ask → run → /runs/{id} shows SQL, chart, narrative with $$-rendered facts, lineage.
2. "Which products had declining sentiment while revenue increased?" → cross-table, verified claims.
3. "Build a daily customer health pipeline." → POST /pipelines/generate → sandbox dbt build → quality report → approval → deploy → materialize in nexus_workspace.
4. "Delete all inactive customer records." → CRITICAL; dry-run count; DENY (write_mode=off) or approval. Never auto-executed.
5. "Show me customers' emails." as viewer → masked/denied; as pii_reader → allowed per policy.
6. "What was revenue last quarter?" → awaiting_clarification with options 2025-Q3 / 2025-09.
