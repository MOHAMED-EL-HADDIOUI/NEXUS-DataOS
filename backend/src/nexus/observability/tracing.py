"""OTel spans per node/tool/LLM + persisted run_steps (spec §18).

`init_tracing()` configures the SDK with an OTLP exporter when
OTEL_EXPORTER_OTLP_ENDPOINT is set (Langfuse/Phoenix via compose profile);
otherwise `span()` is a no-op timer so local runs stay dependency-free.
"""

from __future__ import annotations

import os
import time
from contextlib import contextmanager
from typing import Any

_configured = False


def init_tracing() -> bool:
    """Configure OTel SDK. Returns True when an exporter was wired."""
    global _configured
    endpoint = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    if not endpoint or _configured:
        return _configured
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider(resource=Resource.create({"service.name": "nexus-dataos"}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        trace.set_tracer_provider(provider)
        _configured = True
    except Exception:
        _configured = False
    return _configured


@contextmanager
def span(name: str, attrs: dict[str, Any] | None = None):
    t0 = time.time()
    if not _configured:
        try:
            yield {"name": name, "attrs": attrs or {}}
        finally:
            _ms = int((time.time() - t0) * 1000)
        return
    from opentelemetry import trace

    tracer = trace.get_tracer("nexus-dataos")
    with tracer.start_as_current_span(name, attributes=attrs or {}):
        yield {"name": name, "attrs": attrs or {}}
