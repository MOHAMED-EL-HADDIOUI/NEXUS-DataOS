# Agents

Runtime: `services/RunService.ask()` orchestrates the pipeline in-process;
`agents/graph.py` mirrors it as a LangGraph state machine (MemorySaver
checkpoints; Postgres checkpointer package is the documented swap-in).

Flow: intent gate → plan (LLM) → clarify gate → plan-cache → generate
(semantic-first: MetricCompiler + routers, else LLM) → validate + bounded
repair → policy → approval interrupt → execute (Postgres w/ cost gate, else
SQLite demo) → result-validate (+1 retry) → PII masking → facts → verified
explain → provenance + audit + cache-put.

Trust rule (P1): the LLM never decides safety, numbers, permission, or approval.
Deterministic gates own every choke point. Agent tests assert trajectories
(nodes, retries, failure modes), never wording. Prompts are versioned in
`agents/prompts/*.md` with golden tests.
