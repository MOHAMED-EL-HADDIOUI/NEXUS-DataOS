# Limitations (explicit, not hidden)

- Mock-LLM floor (0.70/1.00) measures the deterministic system; joins and
  multi-source reasoning need real models (real run: 0.68/1.00 on Nemotron 3.5).
- Reasoning models are slow (p95 ≈ 180s) and token-hungry (~20x output); use
  small instruct models for eval loops and the semantic path for cheap questions.
- Cost is exact only for priced models; otherwise `unpriced_models` is reported
  and cost stays 0.0 rather than guessed.
- Demo credentials are weak by design; anonymous access is viewer-only.
- Audit hash chain detects tampering; it cannot prevent a DB superuser rewrite.
- Redis-backed limits degrade to memory when Redis is down (availability over
  strictness; monitor 429s).
- Sandbox `dbt build` needs the compose profile (image + scratch DB); without it
  the quality report honestly says `sandbox-unreachable`.
- No certifications, SOC2, or pen-test coverage claimed. No SLA.
- §3.2 deferred items (K8s, Kafka, SSO, extra connectors, graph DB, streaming,
  multi-tenancy, research agents) are intentionally absent.
