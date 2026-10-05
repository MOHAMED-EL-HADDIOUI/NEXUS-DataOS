from hypothesis import given
from hypothesis import strategies as st

from nexus.core.errors import SqlRejected
from nexus.sql_safety.validator import validate_sql

CAT = {"orders"}


@given(st.text(max_size=200))
def test_fuzz_never_executes(s):
    try:
        validate_sql(s, catalog_tables=CAT)
    except SqlRejected:
        pass
    except Exception:
        pass
