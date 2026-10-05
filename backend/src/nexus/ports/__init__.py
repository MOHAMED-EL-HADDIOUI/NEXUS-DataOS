"""Port Protocols (spec §6.3). Built-ins in adapters/; Phase 5 adds user-repo adapters."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel


class LLMRequest(BaseModel):
    task_type: str
    messages: list[dict[str, str]]
    json_schema: dict[str, Any] | None = None
    data_sensitivity: str = "internal"
    max_tokens: int = 2048
    run_id: str = ""


class LLMResponse(BaseModel):
    text: str = ""
    parsed: dict[str, Any] | None = None
    model: str = "mock"
    tokens_in: int = 0
    tokens_out: int = 0
    cost: float = 0.0
    latency_ms: int = 0
    cache_hit: bool = False


class ModelGateway(Protocol):
    async def complete(self, req: LLMRequest) -> LLMResponse: ...


class CacheKey(BaseModel):
    semantic_hash: str
    connection_id: str
    permission_fingerprint: str
    semantic_version: str
    schema_version: str


class CachedPlan(BaseModel):
    sql: str
    plan: dict[str, Any] = {}
    created_at: str = ""


class SqlCache(Protocol):
    async def get(self, key: CacheKey) -> CachedPlan | None: ...
    async def put(self, key: CacheKey, value: CachedPlan, ttl_s: int) -> None: ...
    async def invalidate(self, *, connection_id: str, tables: list[str]) -> int: ...


class ProvNode(BaseModel):
    id: str
    type: str
    ref: str
    workspace_id: str = "default"


class ProvEdge(BaseModel):
    src: str
    dst: str
    relation: str


class ProvenanceStore(Protocol):
    async def record(self, nodes: list[ProvNode], edges: list[ProvEdge]) -> None: ...
    async def lineage(self, node_id: str, depth: int = 5) -> dict[str, Any]: ...


class PolicyEngine(Protocol):
    def evaluate(self, action: Any, ctx: Any) -> Any: ...


class CatalogSnapshot(BaseModel):
    tables: list[dict[str, Any]] = []
    version: str = "1"


class ExecLimits(BaseModel):
    max_rows: int = 1000
    timeout_ms: int = 30000
    max_bytes: int = 5000000


class ResultSet(BaseModel):
    columns: list[str] = []
    rows: list[list[Any]] = []
    row_count: int = 0
    truncated: bool = False


class Connector(Protocol):
    async def discover(self) -> CatalogSnapshot: ...
    async def execute_readonly(self, sql: Any, limits: ExecLimits) -> ResultSet: ...
