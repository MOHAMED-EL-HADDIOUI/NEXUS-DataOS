"""Load test (Phase 6): LLM stubbed for throughput; separate real-LLM latency run."""

import time

from fastapi.testclient import TestClient

from nexus.api.main import app

c = TestClient(app)
t0 = time.time()
n = 20
for _ in range(n):
    assert c.post("/ask", json={"question": "What was revenue in September 2025?"}).status_code == 200
print(f"{n} asks in {time.time() - t0:.1f}s")
