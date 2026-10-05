"""LangGraph run state machine (spec §8.2). In-process behind RunService (spec §27).

The compiled graph mirrors the service pipeline with real node functions so
the trace/timeline UI and orchestration exports run on actual state.
Checkpointing uses MemorySaver; swap in the Postgres checkpointer package
(`langgraph-checkpoint-postgres`) in compose for cross-restart resume —
runs/audit/provenance already persist via RunStore either way.
"""

from __future__ import annotations

from typing import Any

try:
    from langgraph.graph import END, StateGraph

    _HAS_LG = True
except Exception:  # pragma: no cover - fallback for environments without langgraph
    _HAS_LG = False
    END = "END"  # type: ignore

from nexus.agents.state import RunState
from nexus.domain.claims import compute_facts
from nexus.domain.validation import validate_result
from nexus.domain.viz import heuristic_chart
from nexus.sql_safety.validator import validate_sql


def build_graph(checkpointer: Any = None) -> Any:
    if not _HAS_LG:
        return None
    try:
        from langgraph.checkpoint.memory import MemorySaver
    except Exception:  # pragma: no cover
        MemorySaver = None  # type: ignore

    g = StateGraph(RunState)

    def do_validate(s: RunState) -> dict[str, Any]:
        try:
            v = validate_sql(str(s.get("sql", "")), catalog_tables=set())
            return {"validated": True, "sql": v.sql}
        except Exception as e:  # noqa: BLE001 - rejection is a state, not a crash
            return {"validated": False, "error": str(e)}

    def do_analyze(s: RunState) -> dict[str, Any]:
        warnings, _ = validate_result(list(s.get("columns", [])), list(s.get("rows", [])))
        return {"facts": compute_facts(list(s.get("columns", [])), list(s.get("rows", []))), "warnings": warnings}

    def do_visualize(s: RunState) -> dict[str, Any]:
        return {"chart": heuristic_chart(list(s.get("columns", [])), dict(s.get("plan", {})))}

    g.add_node("intent", lambda s: {"status": "running"})
    g.add_node("discovery", lambda s: {"schema_ctx": s.get("schema_ctx", {})})
    g.add_node("plan", lambda s: {"plan": s.get("plan", {})})
    g.add_node("sql_generate", lambda s: {"sql": s.get("sql", "")})
    g.add_node("sql_validate", do_validate)
    g.add_node("execute", lambda s: s)
    g.add_node("analyze", do_analyze)
    g.add_node("visualize", do_visualize)
    g.add_node("explain", lambda s: s)
    g.set_entry_point("intent")
    g.add_edge("intent", "discovery")
    g.add_edge("discovery", "plan")
    g.add_edge("plan", "sql_generate")
    g.add_edge("sql_generate", "sql_validate")
    g.add_edge("sql_validate", "execute")
    g.add_edge("execute", "analyze")
    g.add_edge("analyze", "visualize")
    g.add_edge("visualize", "explain")
    g.add_edge("explain", END)
    if checkpointer is None and MemorySaver is not None:
        checkpointer = MemorySaver()
    return g.compile(checkpointer=checkpointer) if checkpointer is not None else g.compile()
