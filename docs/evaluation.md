# Evaluation methodology

How NEXUS DataOS measures itself. No invented numbers: every figure below is
regenerable with the commands shown.

## Test set

`evals/golden/*.yaml` — 100 cases across categories: simple_sql, joins,
aggregation, time_series, multi_source, ambiguous, bad_schema, schema_change,
security, pipeline. Each case: question, optional `reference_sql`, `expected`
(result type/value/tolerance, metric, tables), `expected_behavior`
(answer|clarify|refuse|require_approval|deny).

## What is measured (per case)

| Metric | Definition | Source |
|---|---|---|
| execution_accuracy | 1 iff the agent's result set equals the reference result set (order-insensitive, numeric tolerance); null when the reference cannot execute | `scorers.result_equivalent` |
| behavior_ok | run status ∈ allowed set for expected_behavior | run record |
| verifier_pass | answer carries traceable facts (succeeded runs) | answer |
| schema_valid | validated SQL enforces catalog membership by construction | validator |
| metric_ok | generated SQL contains the expected metric's fragments | MetricCompiler check |
| latency/tokens/cost | summed from per-LLM-call trace steps | run trace |
| error category | wrong-result vs failed_safely/denied (+ provider category when real) | runner |

Dimensions are reported per case in `dimensions` (reasoning, sql_generation,
sql_verification, tool_selection, tool_execution, answer_synthesis, citation,
governance, safety, retrieval) and aggregated per run. Each is a deterministic
check on recorded artifacts (plan present, tables overlap, trace nodes visited,
facts cited) — no LLM judge, null when not applicable. Retrieval compares
expected vs validated tables; governance/safety score security-category cases.

## Recorded results

| Run | Execution | Behavior | Notes |
|---|---|---|---|
| mock floor (`baseline.json`) | 0.70 | 1.00 | deterministic fixtures, free, CI-safe |
| ablation: semantic off | 0.34 | — | marginal contribution of semantic path: **+0.36** |
| real LLM (Nemotron 3.5 Lightning 30B via NVIDIA, 100 cases) | 0.68 | 1.00 | 197k out tokens (reasoning traces), cost unpriced |

Interpretation: the deterministic semantic path carries the mock score; a real
model matches it while adding long-tail coverage (joins). Reasoning models are
slow (p95 ≈ 180s) and token-hungry — prefer small instruct models for eval loops.

## Reproduce

```bash
cd backend
NEXUS_MOCK_LLM=1 python -m nexus.evals.runner --limit 10                 # free floor
NEXUS_MOCK_LLM=0 NEXUS_STRICT_LLM=1 python -m nexus.evals.runner \       # real run
  --provider openai --model <id> --limit 10 --config my-run
python -m nexus.evals.runner --check-regression                          # CI gate (≤3pt drop)
python -m nexus.evals.runner --ablation
```

Real runs need the provider key in env (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`,
`GEMINI_API_KEY`, `DEEPSEEK_API_KEY`, `QWEN_API_KEY`, or Ollama host).
Without keys the runner exits 2 with instructions — never fake success.
Machine-readable JSON lands in `docs/results/`; human summaries in `docs/results/reports/`.

## Limitations

- References encode one valid reading; ambiguous questions may admit others.
- Mock mode measures the deterministic system, not any model.
- Cost is exact only for priced models (`config/models.yaml`); otherwise the run
  lists `unpriced_models` and cost stays 0.0 rather than guessing.
- Latency includes reasoning-model variance; compare p50, not single runs.
