# Public benchmark subset (spec §16.4, Phase 6)

Method: import 3–5 databases from a text-to-SQL benchmark (e.g. Spider/BIRD-style) into Postgres, or use a read-only SQLite connector **only inside the benchmark harness**; run the NEXUS pipeline (retrieval + semantic + validation/repair); report as "NEXUS on a subset of X", never as a leaderboard number. Document exact databases, question IDs, and harness code in `backend/src/nexus/evals/benchmark_*.py` before claiming any number.
Status: harness stub in this build; no numbers claimed until `docs/results/benchmark-*.json` exists.
