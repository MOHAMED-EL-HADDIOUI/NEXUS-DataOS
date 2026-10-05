"""RBAC (spec §13.5). Roles: admin, data_engineer, analyst, viewer + capabilities approver, pii_reader."""

from __future__ import annotations

ROLE_PERMS: dict[str, set[str]] = {
    "admin": {
        "data.read",
        "data.write",
        "query.execute",
        "pipeline.create",
        "pipeline.deploy",
        "agent.execute",
        "policy.manage",
        "audit.read",
        "approve",
    },
    "data_engineer": {
        "data.read",
        "data.write",
        "query.execute",
        "pipeline.create",
        "pipeline.deploy",
        "agent.execute",
    },
    "analyst": {"data.read", "query.execute", "agent.execute", "pipeline.create"},
    "viewer": {"data.read", "query.execute"},
}

CAPABILITY_ROLES: dict[str, str] = {"approver": "approver", "pii_reader": "pii_reader"}


def permissions_for(roles: list[str]) -> set[str]:
    perms: set[str] = set()
    for r in roles:
        perms |= ROLE_PERMS.get(r, set())
        if r in ("approver", "pii_reader"):
            perms.add(r)
    return perms


def require_perm(roles: list[str], perm: str) -> bool:
    return perm in permissions_for(roles)


def can_read_table(roles: list[str], grants: dict[str, list[str]] | None, table: str) -> bool:
    if grants is None:
        return True
    allowed = grants.get(table, grants.get("*", []))
    return any(r in allowed for r in roles) or "admin" in roles
