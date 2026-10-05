"""Claim verifier — re-exported from domain (see nexus.domain.claims).

Kept as the conceptual home of the Verifier agent step; services import from
domain to respect the layering in §6.1.
"""

from nexus.domain.claims import ALLOWED_NUM_WORDS, FACT_RE, NUM_RE, compute_facts, verify_narrative

__all__ = ["ALLOWED_NUM_WORDS", "FACT_RE", "NUM_RE", "compute_facts", "verify_narrative"]
