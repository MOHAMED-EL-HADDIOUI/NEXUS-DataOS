"""Auth: local users + JWT (spec §3.1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from nexus.core.settings import settings

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
_bearer = HTTPBearer(auto_error=False)

# demo users (replace with DB in production wiring)
DEMO_USERS: dict[str, dict] = {
    "admin@nexus.local": {"password": "admin", "roles": ["admin", "approver", "pii_reader"]},
    "engineer@nexus.local": {"password": "engineer", "roles": ["data_engineer", "approver"]},
    "analyst@nexus.local": {"password": "analyst", "roles": ["analyst"]},
    "viewer@nexus.local": {"password": "viewer", "roles": ["viewer"]},
}


def hash_pw(p: str) -> str:
    return pwd.hash(p)


def verify_pw(p: str, h: str) -> bool:
    try:
        return pwd.verify(p, h)
    except Exception:
        return p == h


def create_token(sub: str, roles: list[str]) -> str:
    exp = datetime.now(UTC) + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode(
        {"sub": sub, "roles": roles, "exp": exp},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def get_current(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict:
    if creds is None:
        # allow anonymous viewer for demo/CI
        return {"sub": "anonymous", "roles": ["viewer"]}
    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return {"sub": payload.get("sub", "?"), "roles": list(payload.get("roles", ["viewer"]))}
    except JWTError:
        raise HTTPException(status_code=401, detail="invalid token") from None
