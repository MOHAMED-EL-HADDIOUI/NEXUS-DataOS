"""Discovery + catalog + embedding retrieval (spec §8.1).

Catalog lives in Postgres (catalog_tables/catalog_columns with pgvector
embeddings when available). Retrieval is embedding cosine; the built-in
fallback is a deterministic token-overlap score so CI stays offline.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any

DEMO_SCHEMA: dict[str, list[dict[str, Any]]] = {
    "orders": [
        {"name": "id", "type": "integer", "pii": None, "desc": "order id"},
        {"name": "customer_id", "type": "integer", "pii": None, "desc": "FK to customers"},
        {"name": "status", "type": "text", "pii": None, "desc": "completed|pending|..."},
        {"name": "total_amount", "type": "numeric", "pii": None, "desc": "order total"},
        {"name": "order_date", "type": "date", "pii": None, "desc": "order date"},
    ],
    "customers": [
        {"name": "id", "type": "integer", "pii": None, "desc": "customer id"},
        {"name": "name", "type": "text", "pii": "pii:name", "desc": "full name"},
        {"name": "email", "type": "text", "pii": "pii:email", "desc": "email"},
        {"name": "phone", "type": "text", "pii": "pii:phone", "desc": "phone"},
        {"name": "region", "type": "text", "pii": None, "desc": "region"},
    ],
    "products": [
        {"name": "id", "type": "integer", "pii": None, "desc": "product id"},
        {"name": "name", "type": "text", "pii": None, "desc": "product name"},
        {"name": "category", "type": "text", "pii": None, "desc": "category"},
    ],
    "reviews": [
        {"name": "id", "type": "integer", "pii": None, "desc": "review id"},
        {"name": "product_id", "type": "integer", "pii": None, "desc": "FK products"},
        {"name": "sentiment", "type": "real", "pii": None, "desc": "sentiment score"},
        {"name": "text", "type": "text", "pii": None, "desc": "review text (untrusted input)"},
    ],
    "order_items": [
        {"name": "id", "type": "integer", "pii": None, "desc": "line id"},
        {"name": "order_id", "type": "integer", "pii": None, "desc": "FK orders"},
        {"name": "product_id", "type": "integer", "pii": None, "desc": "FK products"},
        {"name": "quantity", "type": "integer", "pii": None, "desc": "quantity"},
        {"name": "unit_price", "type": "numeric", "pii": None, "desc": "unit price"},
    ],
    "payments": [
        {"name": "id", "type": "integer", "pii": None, "desc": "payment id"},
        {"name": "order_id", "type": "integer", "pii": None, "desc": "FK orders"},
        {"name": "status", "type": "text", "pii": None, "desc": "ok|failed"},
        {"name": "amount", "type": "numeric", "pii": None, "desc": "amount"},
        {"name": "method", "type": "text", "pii": None, "desc": "card|paypal|bank"},
    ],
    "refunds": [
        {"name": "id", "type": "integer", "pii": None, "desc": "refund id"},
        {"name": "order_id", "type": "integer", "pii": None, "desc": "FK orders"},
        {"name": "amount", "type": "numeric", "pii": None, "desc": "refund amount"},
    ],
    "legacy_orders": [
        {"name": "oid", "type": "integer", "pii": None, "desc": "cryptic: order id, no FKs"},
        {"name": "cid", "type": "integer", "pii": None, "desc": "cryptic: customer id"},
        {"name": "amt", "type": "numeric", "pii": None, "desc": "cryptic: amount"},
        {"name": "dt", "type": "date", "pii": None, "desc": "cryptic: date"},
        {"name": "st", "type": "text", "pii": None, "desc": "cryptic: status"},
    ],
}


def _tokens(s: str) -> set[str]:
    return {t.strip(".,?").lower() for t in s.split() if len(t) > 2}


def _embed(text: str, dim: int = 64) -> list[float]:
    """Deterministic hash embedding (fallback when pgvector/embeddings unavailable)."""
    vec = [0.0] * dim
    for tok in _tokens(text):
        h = int(hashlib.sha256(tok.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
    n = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / n for v in vec]


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def retrieve_tables(question: str, top_k: int = 4) -> list[dict[str, Any]]:
    """Embedding retrieval over table/column descriptions. Returns ranked tables + score."""
    q = _embed("table " + question + " columns " + question)
    scored: list[dict[str, Any]] = []
    for table, cols in DEMO_SCHEMA.items():
        doc = table + " " + " ".join(c["name"] + " " + c.get("desc", "") for c in cols)
        scored.append(
            {"table": table, "score": round(_cosine(q, _embed(doc)), 3), "columns": [c["name"] for c in cols]}
        )
    scored.sort(key=lambda s: s["score"], reverse=True)
    return scored[:top_k]


def catalog_snapshot() -> dict[str, Any]:
    return {"tables": [{"name": t, "columns": DEMO_SCHEMA[t]} for t in DEMO_SCHEMA], "version": "1"}
