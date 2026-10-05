# ADR-0008: real-LLM evaluation with honest cost gaps

Context: mock floor (0.70/1.00) measures determinism, not models; only an NVIDIA
key was available, serving Nemotron reasoning models with unknown pricing.
Decision: run the full golden set against Nemotron 3.5 Lightning 30B (0.68/1.00),
record `unpriced_models` with cost 0.0 rather than inventing prices, and keep the
mock floor as the CI gate. Reasoning traces inflate output tokens ~20x.
Consequences: real-model evidence exists; cost claims stay absent until pricing
is published; eval-smoke stays the cheap loop.
