# Security

What NEXUS DataOS actually enforces, and what it does not claim. See also
`docs/threat-model.md` (threat → mitigation table).
## Authentication & authorization

- Local users + JWT (`api/deps.py`). Algorithm pinned from config; expiry enforced;
  invalid tokens → 401. Demo passwords are plaintext **by documented demo design** —
  replace `DEMO_USERS` with DB-backed hashes before any shared deployment.
- RBAC roles: admin, data_engineer, analyst, viewer + `approver`, `pii_reader`
  capabilities. Checks happen in `ToolGateway` and SQL validation, never in prompts
  (`governance/rbac.py`, tested).
- Anonymous requests get viewer-only access. Write paths require login.

## SQL safety (§9, all deterministic, all tested in `tests/security/`)

sqlglot parse → single statement → SELECT/WITH-only allowlist → function denylist
(`pg_sleep`, `pg_read_file`, `dblink`, `lo_*`, …) → object allowlist against the
catalog → RBAC/column policy → LIMIT clamp + cross-join rejection → EXPLAIN cost
gate → read-only role, `statement_timeout`, read-only transaction, rollback.

## Injection resistance

- Prompt injection via data: row values are rendered as data, never instructions;
  the question-risk gate refuses override phrasing (`tests/security/test_governance_full.py`).
- Armored against: stacked statements, comment/whitespace/unicode tricks,
  data-modifying CTEs, `SELECT INTO`, `COPY PROGRAM`, `SET ROLE/set_config`,
  system-catalog access, hypothesis-fuzzed validator inputs.

## Approvals & audit

- Hash-bound, single-use, expiring approvals; approver ≠ requester; replay and
  payload-swap rejected (tested). Every decision audited with `policy_version`.
- Audit log is append-only with a hash chain (`prev_hash` → `hash`); verify with
  the chain test in `tests/integration/test_round2.py`.

## Data protection

- PII column tags + `llm_data_exposure` (none/aggregates/masked_rows); raw PII needs
  `pii_reader`, else masked or denied (tested for both roles).
- OAuth-style secret handling: provider keys live in env only; `redact()` strips
  key-like strings from every error/log path (tested); request bodies for REST
  ingestion accept an env-var *name*, never the secret.
- SSRF guard on REST ingestion: non-http schemes, embedded credentials, and
  cloud-metadata/link-local/multicast targets are blocked; loopback/RFC1918 stay
  allowed by documented design (personal tool).

## Transport & abuse controls

- CORS allowlist from `CORS_ORIGINS` (default localhost:3000 only) — never `*`.
- Per-user rate limits (Redis when reachable, memory fallback) + per-run/per-user
  token budgets + per-run cost/call budgets → `failed_safely`, never 500s.
- Idempotency keys on run creation; X-Request-ID correlation on every response.
- Tool arguments validated against registered JSON schemas before risk
  classification (spec §6.2 step 2); unknown tools and malformed payloads rejected.
- Input caps: questions ≤4000 chars, CSV ≤10k rows, REST ≤10MB/10k rows,
  composition project ≤2MB, sandbox output ≤64KB.
- Sandbox: non-root, read-only FS, tmpfs workdir, internal-only network to the
  scratch DB, least-privilege role, timeouts, output caps, AST pre-gate.

## Known limitations (not hidden)

- Demo credentials are weak by design; JWT secret must be set in production.
- Frontend uses `localStorage` tokens (XSS would expose them) — no inline HTML
  rendering anywhere (`dangerouslySetInnerHTML` absent, verified), CSP headers
  are a deployment concern and not yet set by the app.
- Audit hash chain detects tampering; it does not prevent a DB superuser rewrite.
- Redis-backed limits degrade to memory when Redis is down (fail-open for
  availability, logged via 429 absence — monitor `pending_approvals`/429s).
- Never claimed: absolute security, certifications, SOC2, pen-test coverage.
