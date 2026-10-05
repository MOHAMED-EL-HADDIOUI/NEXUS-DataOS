# ADR-0004: Semantic-first generation + deterministic routers

Context: mock-LLM SQL is generic; metric definitions must come from the
semantic layer, not the LLM (spec §10).
Decision: try deterministic semantic_sql() (MetricCompiler + count / trend /
projection / stats / dup routers, month grounding) before the LLM; LLM fills
only free-form gaps. Measured ablation: 0.70 vs 0.34 without it (+0.36).
Consequences: fewer LLM calls, governed metric definitions, mock floor 0.70;
joins/multi-source still need a real LLM.
