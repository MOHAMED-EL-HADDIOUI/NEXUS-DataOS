"""Built-in ProvenanceStore: Postgres tables + recursive CTE (spec §12). In-memory fallback for tests."""

from __future__ import annotations

from typing import Any

from nexus.ports import ProvEdge, ProvNode


class InMemoryProvenance:
    def __init__(self) -> None:
        self.nodes: dict[str, ProvNode] = {}
        self.edges: list[ProvEdge] = []

    async def record(self, nodes: list[ProvNode], edges: list[ProvEdge]) -> None:
        for n in nodes:
            self.nodes[n.id] = n
        self.edges.extend(edges)

    async def lineage(self, node_id: str, depth: int = 5) -> dict[str, Any]:
        seen = {node_id}
        frontier = [node_id]
        out_nodes = [self.nodes[node_id].model_dump()] if node_id in self.nodes else []
        out_edges: list[dict[str, Any]] = []
        for _ in range(depth):
            nxt: list[str] = []
            for e in self.edges:
                if e.dst in frontier and e.src not in seen:
                    seen.add(e.src)
                    nxt.append(e.src)
                    if e.src in self.nodes:
                        out_nodes.append(self.nodes[e.src].model_dump())
                    out_edges.append(e.model_dump())
                elif e.src in frontier and e.dst not in seen:
                    seen.add(e.dst)
                    nxt.append(e.dst)
            frontier = nxt
            if not frontier:
                break
        return {"nodes": out_nodes, "edges": out_edges}
