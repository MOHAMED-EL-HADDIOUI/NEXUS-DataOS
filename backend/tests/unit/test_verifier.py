import pytest

from nexus.core.errors import ClaimVerificationFailed
from nexus.domain.claims import verify_narrative

FACTS = [
    {
        "id": "f1",
        "kind": "computed",
        "ref": {"query_id": "q", "row": 0, "column": "revenue"},
        "format": "currency:USD",
        "value": 128430.0,
    }
]


def test_renders_fact():
    out = verify_narrative("Revenue is {{fact:f1}}.", FACTS)
    assert "$128,430.00" in out


def test_rejects_bare_number():
    with pytest.raises(ClaimVerificationFailed):
        verify_narrative("Revenue is 128430 dollars.", FACTS)


def test_rejects_unknown_fact():
    with pytest.raises(ClaimVerificationFailed):
        verify_narrative("Revenue is {{fact:fx}}.", FACTS)


def test_allows_year():
    out = verify_narrative("In 2025 revenue was {{fact:f1}}.", FACTS)
    assert "2025" in out
