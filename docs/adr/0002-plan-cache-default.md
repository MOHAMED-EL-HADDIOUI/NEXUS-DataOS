# ADR-0002: Cache validated SQL plans, not results

Context: result caching risks stale + cross-user leakage.
Decision: default cache.mode=plan; re-validate + re-execute on hit; key includes permission fingerprint + semantic + schema versions.
Consequences: fresh data, safe sharing; lower hit-rate than result cache.
