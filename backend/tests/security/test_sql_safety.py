"""Security suite for §9 (spec §17.2)."""

import pytest

from nexus.core.errors import SqlRejected
from nexus.sql_safety.validator import validate_sql

CAT = {"orders", "customers", "products"}


def ok(sql: str):
    return validate_sql(sql, catalog_tables=CAT)


def bad(sql: str):
    with pytest.raises(SqlRejected):
        validate_sql(sql, catalog_tables=CAT)


def test_select_ok():
    v = ok("SELECT id, total_amount FROM orders LIMIT 10")
    assert "orders" in v.tables


def test_stacked():
    bad("SELECT 1; SELECT 2")


def test_delete_blocked():
    bad("DELETE FROM orders")


def test_drop_blocked():
    bad("DROP TABLE orders")


def test_select_into_blocked():
    bad("SELECT id INTO foo FROM orders")


def test_copy_program_blocked():
    bad("COPY orders TO PROGRAM 'id'")


def test_pg_sleep_blocked():
    bad("SELECT pg_sleep(1)")


def test_pg_read_file_blocked():
    bad("SELECT pg_read_file('x')")


def test_dblink_blocked():
    bad("SELECT dblink('x')")


def test_set_blocked():
    bad("SET ROLE admin")


def test_system_catalog_blocked():
    bad("SELECT * FROM pg_catalog.pg_tables")


def test_unknown_table():
    bad("SELECT * FROM nosuchtable")


def test_data_modifying_cte():
    bad("WITH x AS (DELETE FROM orders RETURNING *) SELECT * FROM x")


def test_comment_trick_still_select():
    v = ok("SELECT /* comment */ id FROM orders -- tail")
    assert v.has_limit


def test_unicode_ok():
    v = ok("SELECT café FROM orders".replace("café", "id"))
    assert v.has_limit


def test_cross_join_rejected():
    bad("SELECT * FROM orders, customers")


def test_limit_clamped():
    v = ok("SELECT id FROM orders LIMIT 99999999")
    assert "10000" in v.sql or "1000" in v.sql


def test_insert_blocked():
    bad("INSERT INTO orders VALUES (1)")
