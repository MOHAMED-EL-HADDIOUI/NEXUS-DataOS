# ADR-0001: Postgres-only SQL path, CSV via scratch schema

Context: spec allows Postgres + CSV + REST. Multiple dialects raise safety surface.
Decision: SQL path stays Postgres-only (sqlglot postgres); CSV uploaded into per-upload Postgres schema; REST ingested to scratch schema.
Consequences: single validator; simpler allowlists; extra ingest step.
