"""Postgres-backed ProvenanceStore (spec §12) + recursive-CTE lineage query.

Tables: prov_nodes(id, type, ref, workspace_id, created_at),
prov_edges(src, dst, relation, created_at). Lineage uses a recursive CTE
with depth limit; the in-memory adapter stays the default for tests.
"""

from __future__ import annotations

from typing import Any

LINEAGE_CTE = """
WITH RECURSIVE lineage(node_id, depth) AS (
  SELECT :node_id, 0
  UNION
  SELECT e.src, l.depth + 1 FROM prov_edges e JOIN lineage l ON e.dst = l.node_id
   WHERE l.depth < :depth
  UNION
  SELECT e.dst, l.depth + 1 FROM prov_edges e JOIN lineage l ON e.src = l.node_id
   WHERE l.depth < :depth
)
SELECT n.id, n.type, n.ref FROM prov_nodes n JOIN lineage l ON n.id = l.node_id
"""


class PostgresProvenance:
    def __init__(self, engine: Any) -> None:
        self._engine = engine

    async def record(self, nodes: list[Any], edges: list[Any]) -> None:
        from sqlalchemy import text

        async with self._engine.begin() as conn:
            for n in nodes:
                await conn.execute(
                    text(
                        "INSERT INTO prov_nodes (id, type, ref, workspace_id) VALUES "
                        "(:id, :type, :ref, :ws) ON CONFLICT (id) DO NOTHING"
                    ),
                    {"id": n.id, "type": n.type, "ref": n.ref, "ws": getattr(n, "workspace_id", "default")},
                )
            for e in edges:
                await conn.execute(
                    text(
                        "INSERT INTO prov_edges (id, src, dst, relation, workspace_id) VALUES "
                        "(:id, :src, :dst, :rel, :ws) ON CONFLICT (id) DO NOTHING"
                    ),
                    {
                        "id": f"{e.src}->{e.dst}:{e.relation}",
                        "src": e.src,
                        "dst": e.dst,
                        "rel": e.relation,
                        "ws": "default",
                    },
                )

    async def lineage(self, node_id: str, depth: int = 5) -> dict[str, Any]:
        from sqlalchemy import text

        async with self._engine.connect() as conn:
            res = await conn.execute(text(LINEAGE_CTE), {"node_id": node_id, "depth": depth})
            nodes = [{"id": r[0], "type": r[1], "ref": r[2]} for r in res.fetchall()]
            eres = await conn.execute(
                text("SELECT src, dst, relation FROM prov_edges WHERE src = :n OR dst = :n"),
                {"n": node_id},
            )
            edges = [{"src": r[0], "dst": r[1], "relation": r[2]} for r in eres.fetchall()]
        return {"nodes": nodes, "edges": edges}
