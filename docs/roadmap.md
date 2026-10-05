# Roadmap & limitations

Implemented: governed NL→SQL with verification, semantic layer, RBAC/PII/approvals/
audit, provenance+lineage, plan cache, dbt pipeline flow with sandbox `dbt build`,
eval harness (100 golden, ablation, regression gate), 6-provider LLM abstraction,
REST ingestion, dashboards, launch video.

In progress: real-LLM score climbing (joins need stronger models), per-model budget
tuning, benchmark-subset runs.

Planned (needs keys/repos/time): public text-to-SQL subset ("NEXUS on a subset of X",
never a leaderboard), k6 rig, openapi-typescript generation, Dagster-server
registration, `dbt parse` parity note, benchmark dashboards.

Deferred by spec §3.2 (do not build unless asked): Kubernetes/Helm, Kafka/streaming,
multi-tenancy, extra connectors (Snowflake/BigQuery/MySQL/S3/Parquet), Neo4j, MinIO,
Airflow, OPA/Cedar, OIDC/SSO, gVisor/Firecracker, research/web agents.

Limitations (honest): mock floor 0.70 exec — joins need real models; reasoning
models are slow/token-hungry; demo credentials are weak by design; audit chain
detects but does not prevent superuser rewrites; no certifications claimed.
