"""Result validator rules — re-exported from domain (see nexus.domain.validation).

Kept as the conceptual home of the Validator agent step; services import from
domain to respect the layering in §6.1.
"""

from nexus.domain.validation import reliability_score, validate_result

__all__ = ["reliability_score", "validate_result"]
