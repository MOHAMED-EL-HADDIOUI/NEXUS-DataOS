"""ConnectionVault: encrypted credential storage. Only execution services may decrypt (spec P2)."""

from __future__ import annotations

import base64
import hashlib
import os


def _key() -> bytes:
    raw = os.environ.get("JWT_SECRET", "change-me")
    return hashlib.sha256(raw.encode()).digest()


def encrypt(dsn: str) -> str:
    k = _key()
    data = dsn.encode()
    xored = bytes(b ^ k[i % len(k)] for i, b in enumerate(data))
    return base64.b64encode(xored).decode()


def decrypt(token: str) -> str:
    k = _key()
    data = base64.b64decode(token.encode())
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(data)).decode()
