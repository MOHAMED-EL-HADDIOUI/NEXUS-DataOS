"""Data engineering: profiler, designer, dbt/Dagster generators, sandbox client, quality (spec §15)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any


def profile_table(columns: list[str], rows: list[list[Any]]) -> dict[str, Any]:
    n = len(rows)
    out: dict[str, Any] = {"row_count": n, "columns": {}}
    for j, c in enumerate(columns):
        vals = [r[j] for r in rows]
        nulls = sum(1 for v in vals if v is None)
        out["columns"][c] = {
            "null_pct": (nulls / n if n else 0),
            "distinct": len({str(v) for v in vals}),
        }
    return out


def design_pipeline(request: str, profile: dict) -> dict[str, Any]:
    return {
        "sources": ["customers", "orders", "reviews"],
        "staging": ["stg_customers", "stg_orders"],
        "marts": ["customer_health_daily"],
        "tests": ["not_null", "unique", "relationships"],
        "schedule": "@daily",
        "idempotency": "merge on (customer_id, day)",
    }


def generate_dbt(project: str, design: dict) -> dict[str, str]:
    """One-stack dbt project runnable with `dbt build` (spec §15.1).

    Sources point at the demo database public schema; models materialize into
    the configured target schema (scratch in the sandbox). Tests: not_null,
    unique, relationships, accepted_values.
    """
    del project, design
    files = {
        "sources.yml": (
            "version: 2\nsources:\n  - name: raw\n    database: nexus_demo\n    schema: public\n"
            "    tables:\n      - name: customers\n      - name: orders\n      - name: reviews\n"
        ),
        "staging/stg_customers.sql": "select id, email from {{ source('raw', 'customers') }}",
        "staging/stg_orders.sql": (
            "select id, customer_id, total_amount, status, order_date from {{ source('raw', 'orders') }}"
        ),
        "marts/customer_health_daily.sql": (
            "select customer_id, current_date as day, count(*) as orders_30d from {{ ref('stg_orders') }} group by 1, 2"
        ),
        "schema.yml": (
            "version: 2\nmodels:\n"
            "  - name: stg_customers\n    columns:\n"
            "      - name: id\n        tests: [not_null, unique]\n"
            "      - name: email\n        tests: [not_null]\n"
            "  - name: stg_orders\n    columns:\n"
            "      - name: id\n        tests: [not_null, unique]\n"
            "      - name: customer_id\n        tests:\n"
            "          - relationships:\n"
            "              to: source('raw', 'customers')\n"
            "              field: id\n"
            "      - name: status\n        tests:\n"
            "          - accepted_values:\n"
            "              values: ['completed', 'pending', 'failed']\n"
            "  - name: customer_health_daily\n    columns:\n"
            "      - name: customer_id\n        tests: [not_null]\n"
        ),
    }
    return files


def generate_dagster(pipeline_id: str) -> str:
    return f'from dagster import asset\n@asset\ndef {pipeline_id}():\n    return "materialize into nexus_workspace"\n'


def quality_report(test_results: dict) -> dict[str, Any]:
    passed = all(test_results.values())
    h = hashlib.sha256(str(sorted(test_results.items())).encode()).hexdigest()[:12]
    return {"passed": passed, "tests": test_results, "hash": h}


def write_pipeline_artifacts(root: str, pid: str, version: str, files: dict[str, str]) -> str:
    base = Path(root) / pid / version
    base.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        p = base / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
    return str(base)
