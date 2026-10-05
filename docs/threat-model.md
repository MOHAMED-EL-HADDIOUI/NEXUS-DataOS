# Threat model (spec §17.1)

Assets: source data, DB credentials, PII columns, audit log, pipeline
artifacts, plan cache. Actors: viewer/analyst/engineer/admin, approver,
external LLM providers (untrusted for data), data values (untrusted input).
Trust boundaries: LLM ↔ ToolGateway ↔ execution services ↔ databases;
sandbox container isolation as the exec boundary (AST gate is depth only).

| Threat | Mitigation (where) |
|---|---|
| Destructive / stacked / hidden-write SQL | validator.py + read-only role + txn rollback + question_risk gate |
| Prompt injection via data (cells, CSV, reviews) | delimited data blocks; verifier renders facts as data; ToolGateway validates regardless of LLM text; injection gate refuses override phrasing |
| Credential exposure to LLM | db/vault.py; connectors only; never in prompts/logs (tests assert) |
| PII leakage to external LLM | column tags, llm_data_exposure, mask_rows before LLM, private→local routing |
| Cross-user leakage via cache | permission fingerprint in key; plan-only default (test) |
| Approval abuse (replay, swap, self) | ApprovalRequest hash binding, expiry, single-use, approver≠requester (tests) |
| Sandbox escape / resource abuse | container isolation, no network, cgroup limits, timeouts (tests) |
| Export exfiltration | EXPORT risk class; PII export → approval (test) |
| Runaway cost / DoS | rate limits (429 test), per-run token budgets, SQL cost gate, timeouts |
| Audit tampering | append-only list + AuditLog model (insert-only role in migration), hash chain |

Residual risks: novel injection encodings (covered by growing eval cases);
cost-gate estimate error (timeouts + caps backstop); cache freshness
approximate (TTL + version invalidation, documented).
