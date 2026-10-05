# NEXUS DataOS — Launch Video Plan (brag)

- Invocation: premium cinematic, technically credible, ~20s, landscape 1920x1080, music on, no voice.
- Tone: `cinematic` preset, disciplined by no-fabrication laws (every number below is measured).
- Product angle: an intelligent operating layer between enterprise data, AI agents, and decisions —
  NOT "chat with your data".
- Hook (first 2s): fragmented sources converging on the NEXUS mark + "Your data is everywhere."

## Verified facts (allowed on screen)

| Fact | Source |
|---|---|
| Revenue is 84548.45 (September 2025, live answer) | shot-ask.png, live API run |
| Execution accuracy 0.70, behavior 1.00, 100 golden cases | docs/results, eval runner |
| Semantic layer contribution +0.36 (ablation) | docs/results/ablation.md |
| 73 backend tests passing | pytest |
| Stack: Next.js, FastAPI, LangGraph, Postgres+pgvector, Redis, dbt+Dagster, OTel | repo |

## Forbidden

Benchmarks, customers, revenue of a company, user counts, percentages beyond the table
above, fake integrations, fake certifications, fake autonomy, chain-of-thought display.

## Storyboard (total 20.0s, 30fps)

### S1 — DATA EVERYWHERE (0.0–3.0)
Visual: dark #0b1220 field. Six source chips (PostgreSQL, CSV upload, REST API,
Reviews, Payments, Refunds) drift from edges and converge into the NEXUS mark at
center; thin connector lines draw themselves. Motion = convergence, nothing decorative.
Text (kinetic, holds 1.2s settled): "Your data is everywhere."
Audio: low system swell + 6 soft ticks as chips dock.

### S2 — ONE INTELLIGENT DATA LAYER (3.0–6.5)
Visual: horizontal architecture ribbon animates left→right:
INGEST → CATALOG → QUERY → KNOWLEDGE → RAG · AGENTS → ACTION. Each node lights as a
pulse travels the ribbon. Real stack names under nodes (Postgres, pgvector, LangGraph…).
Text: "One intelligent data layer."
Audio: pulse ticks riding the traveling light.

### S3 — ASK → REASON → ACT, hero (6.5–12.0)
Visual: REAL shot-ask.png, slow push-in (1.04x). Typewriter overlay asks
"What was revenue in September 2025?" Cut to answer zone: "Revenue is 84548.45."
Hard cut to REAL shot-trace.png; step pills light in sequence:
PLAN → VALIDATE → EXECUTE → VERIFY (trace UI, never model reasoning).
Text: none over the answer (let the product speak); small caption "validated · verified · traced".
Audio: UI click on Run, cash-register-free soft confirm on answer, tick per trace step.

### S4 — AGENTIC DATA OPERATIONS (12.0–15.5)
Visual: 3-up sweep — REAL shot-pipelines.png (generate→approve→deploy),
REAL shot-dashboard.png (KPIs), REAL shot-approvals.png (hash card).
Text: "Beyond answers: pipelines, approvals, costs."
Audio: three rising blips, one per panel.

### S5 — TRUST LAYER (15.5–17.5)
Visual: fast badge cascade over darkened approvals shot:
DENIED destructive request · hash-bound APPROVAL · append-only AUDIT · 0.70/1.00 eval.
Text: "Built for governed AI data workflows." (factual wording chosen deliberately)
Audio: single low impact + resolve.

### S6 — REVEAL (17.5–20.0)
Visual: strongest interface (shot-home.png hero) crossfades to black; NEXUS mark
draws in, wordmark "NEXUS DataOS", subtitle "The AI-Native Operating System for
Enterprise Data", then "Connect. Understand. Act." Hold 2.5s readable.
Audio: swell resolves, final soft impact, 1s tail.

## Music cue guidance

Original generated bed (no licensed music): 92 BPM tech pulse, terms: subtle,
futuristic, controlled. Cuts at 3.0 / 6.5 / 12.0 / 15.5 / 17.5 get soft impacts;
answer moment (∼10.2s) gets the single brightest tick. Duck −6 dB under SFX ticks.

## Assets

- brag-output/assets/shots/shot-{home,ask,trace,dashboard,approvals,catalog,pipelines,about}.png
  — real captures, dark theme, 1920x1080, from the live stack.
- Logo redrawn as vector in-composition (matches frontend NexusMark).
- Fonts: Fira Sans (titles), Fira Code (numbers/code) — same as product.
