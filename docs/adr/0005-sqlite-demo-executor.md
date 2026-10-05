# ADR-0005: SQLite demo executor with Postgres dialect translation

Context: CI has no Postgres; eval needs real computed rows (spec §16.2).
Decision: in-process SQLite demo source; translate Postgres-only idioms
(DATE_TRUNC/PERCENTILE_CONT/STDDEV) deterministically on both reference and
generated SQL so equivalence stays fair. Compose uses real Postgres via
seed materialization.
Consequences: 100/100 golden measurable offline; translation is a test-only
stand-in, never in the safety path (validator stays Postgres-only).
