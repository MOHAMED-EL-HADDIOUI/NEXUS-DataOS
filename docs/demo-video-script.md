# Demo video script (2–3 min, Phase 6)

0:00 — `docker compose up`, `make seed`. Show Ask page.
0:20 — Q1 "Why did revenue change in September?" → SQL + chart + evidence + lineage view.
0:50 — Q5 "Show me customers' emails" as viewer (masked) vs pii_reader (allowed).
1:10 — Q4 "Delete all inactive customer records" → DENY / hash-bound approval card.
1:30 — Pipeline: "Build a daily customer health pipeline" → dbt files → sandbox build → quality report → approve → deploy.
1:55 — Eval page: ablation table + regression chart from docs/results/.
2:10 — Audit trail with policy_version; close with limitations (spec §26 honed).
