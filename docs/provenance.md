# Provenance

Tables `prov_nodes(id, type, ref, workspace_id, created_at)` /
`prov_edges(src, dst, relation, created_at)`. Node types: dataset, table, column,
metric, query, result, fact, claim, pipeline, pipeline_version, run, agent_step,
user, report. Relations: defined_by, computed_from, queried_by, derived_from,
produced_by, approved_by, reported_in.

`GET /runs/{id}/lineage` runs a recursive CTE with depth limit and returns the
graph plus `semantic_version` / `policy_version`. UI: run page renders the chain.
Phase-5 EchoGraph adapter reuses this contract; built-in is Postgres.
