# Caching

Default caches the validated SQL **plan**, never results: on a hit the LLM
planning/generation is skipped but validation, policy and execution still run
(fresh data). Key = semantic hash + connection + permission fingerprint (roles +
column policies) + semantic_version + schema_version. Only succeeded, verified
runs are cached. Cross-permission hits are impossible by key construction
(tested). Invalidation: semantic-version bump (`PUT /semantic/metrics` clears),
catalog edits and CSV/REST ingestion invalidate affected entries, plus TTL.
Freshness is approximate — documented, not hidden. Hit rate and savings in
`/metrics`. Result-cache mode exists in config but plan-cache is the default.
