# ADR-0006: provider abstraction for real-LLM validation

Context: provider HTTP logic lived inline in the gateway; DeepSeek/Qwen/Gemini
missing; failures silently fell back to mock.
Decision: one class per API shape in `model_gateway/providers.py` (OpenAI-compatible
covers OpenAI/DeepSeek/Qwen), bounded retry/backoff, structured ProviderError with
redaction, request IDs, versioned pricing; strict mode for eval, degraded fallback
for serving. No provider logic in domain/services.
Consequences: 6 providers testable offline; real failures visible in eval; mock CI unchanged.
