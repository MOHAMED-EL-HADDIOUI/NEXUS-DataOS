# ADR-0003: Mocked LLMs in CI, real LLMs only via make eval*

Context: CI must be free/deterministic (spec §0.4); quality claims need real runs.
Decision: BuiltinModelGateway returns deterministic fixtures; tests + PR CI use mocks; `make eval*` hits real providers via config/models.yaml + .env keys and writes docs/results/.
Consequences: fast CI; eval numbers honest and reproducible.
