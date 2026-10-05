# Governance & provenance

Governance: deterministic risk classifier (§13.1 table) → YAML policy engine
(no LLM) → ALLOW / REQUIRE_APPROVAL / DENY with reason codes + policy_version.
Write modes per connection (`off` default; `approval_required` adds dry-run row
counts — demo runs `off`). Approvals bind to artifact hash, expire, reject
replay/swap/self-approval. Roles: admin, data_engineer, analyst, viewer +
approver/pii_reader, enforced in ToolGateway + SQL validation.

Provenance: `prov_nodes`/`prov_edges` (Postgres; recursive-CTE lineage endpoint).
Every answer resolves fact → result → query → tables/columns → connection.
Audit: append-only + hash chain (`prev_hash`→`hash`), policy_version on every row.

See `docs/security.md` (controls) and `docs/threat-model.md` (threats).
