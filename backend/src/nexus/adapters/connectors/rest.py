"""REST source ingestion (spec §3.1: read-only configured source → scratch schema).

Pipeline: fetch (paginated, bounded, retry-safe) → validate → normalize →
register (same registry path as CSV upload → catalog + validation + audit).

SSRF posture (documented): block cloud-metadata/link-local/multicast addresses,
non-http(s) schemes, and credentials embedded in URLs. Loopback and RFC1918 are
ALLOWED by design (personal tool; LAN devices are legitimate sources) — auth
headers are only ever sent to the explicitly configured host.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from typing import Any
from urllib.parse import urlparse

_ALLOWED_SCHEMES = {"http", "https"}
_BLOCKED_NETS = [
    ipaddress.ip_network("169.254.0.0/16"),  # cloud metadata + link-local
    ipaddress.ip_network("224.0.0.0/4"),  # multicast
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("ff00::/8"),
]

MAX_ROWS = 10000
MAX_BYTES = 10_000_000


class RestError(Exception):
    """Typed ingestion failure. category: auth|forbidden|validation|timeout|oversized|partial|network."""

    def __init__(self, category: str, message: str, *, progress: dict[str, Any] | None = None) -> None:
        self.category = category
        self.progress = progress or {}
        super().__init__(f"[rest:{category}] {message}")


def check_url(raw: str) -> str:
    """Validate a source URL. Returns normalized URL or raises RestError."""
    u = urlparse(raw.strip())
    if u.scheme not in _ALLOWED_SCHEMES:
        raise RestError("validation", f"only http(s) sources allowed, got scheme {u.scheme!r}")
    if not u.hostname:
        raise RestError("validation", "URL has no host")
    if "@" in (u.netloc or ""):
        raise RestError("validation", "credentials embedded in URL are forbidden")
    try:
        infos = socket.getaddrinfo(u.hostname, None)
    except OSError as e:
        raise RestError("network", f"cannot resolve host {u.hostname}: {e}") from None
    for _, _, _, _, sockaddr in infos:
        try:
            ip = ipaddress.ip_address(sockaddr[0])
        except ValueError:
            continue
        if any(ip in net for net in _BLOCKED_NETS):
            raise RestError("validation", f"host {u.hostname} resolves to blocked address {ip}")
    return raw.strip()


def _safe_col(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(name)).strip("_") or "col"
    return cleaned[:60]


def validate_rows(rows: Any) -> tuple[list[str], list[dict[str, Any]]]:
    """Validate + normalize a decoded payload. Returns (columns, rows)."""
    if not isinstance(rows, list) or not rows:
        raise RestError("validation", "payload must be a non-empty JSON array of objects")
    if any(not isinstance(r, dict) for r in rows):
        raise RestError("validation", "every row must be a JSON object")
    cols = [_safe_col(c) for c in rows[0].keys()]
    if not cols:
        raise RestError("validation", "rows have no columns")
    norm = [
        {
            c: (v if isinstance(v, (str, int, float, bool)) or v is None else str(v))
            for c, v in ((cc, r.get(orig)) for cc, orig in zip(cols, rows[0].keys(), strict=True))
        }
        for r in rows[:MAX_ROWS]
    ]
    size = len(str(norm))
    if size > MAX_BYTES:
        raise RestError("oversized", f"payload {size} bytes exceeds {MAX_BYTES} cap")
    return cols, norm


class RestSource:
    """Configured read-only source with bounded, retry-safe pagination."""

    def __init__(
        self,
        base_url: str,
        *,
        path: str = "",
        page_param: str = "page",
        per_page_param: str = "per_page",
        per_page: int = 100,
        max_pages: int = 20,
        timeout_s: float = 30.0,
        max_retries: int = 3,
    ) -> None:
        self.base_url = check_url(base_url)
        self.path = path.lstrip("/")
        self.page_param = page_param
        self.per_page_param = per_page_param
        self.per_page = per_page
        self.max_pages = max_pages
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    def url(self, page: int) -> str:
        sep = "&" if "?" in f"{self.base_url}/{self.path}" else "?"
        return f"{self.base_url}/{self.path}{sep}{self.page_param}={page}&{self.per_page_param}={self.per_page}"

    async def fetch_all(self, headers: dict[str, str] | None = None, client: Any = None) -> list[dict[str, Any]]:
        import httpx

        own = client is None
        c = client or httpx.AsyncClient(timeout=self.timeout_s)
        out: list[dict[str, Any]] = []
        try:
            for page in range(1, self.max_pages + 1):
                url = check_url(self.url(page))
                data = await self._get_page(c, url, headers or {}, page)
                rows = data if isinstance(data, list) else data.get("items", data.get("data", []))
                if not isinstance(rows, list) or not rows:
                    break
                out.extend(rows)
                if len(rows) < self.per_page or len(out) >= MAX_ROWS:
                    break
            return out[:MAX_ROWS]
        finally:
            if own:
                try:
                    await c.aclose()
                except Exception:
                    pass

    async def _get_page(self, c: Any, url: str, headers: dict[str, str], page: int) -> Any:
        import httpx

        last: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                r = await c.get(url, headers=headers)
            except httpx.TimeoutException as e:
                last = RestError("timeout", f"page {page} timed out: {e}", progress={"pages_done": page - 1})
            except httpx.HTTPError as e:
                last = RestError("network", f"page {page} transport error: {e}", progress={"pages_done": page - 1})
            else:
                if r.status_code == 401:
                    raise RestError("auth", f"page {page}: unauthorized (check credentials)")
                if r.status_code == 403:
                    raise RestError("forbidden", f"page {page}: forbidden")
                if r.status_code == 429 or r.status_code >= 500:
                    last = RestError(
                        "timeout" if r.status_code == 429 else "partial",
                        f"page {page}: HTTP {r.status_code}",
                        progress={"pages_done": page - 1},
                    )
                else:
                    try:
                        return r.json()
                    except Exception as e:
                        raise RestError("validation", f"page {page}: malformed JSON: {e}") from None
            if attempt >= self.max_retries and last is not None:
                raise last
            await _backoff(attempt)
        raise last  # pragma: no cover


async def _backoff(attempt: int) -> None:
    import asyncio
    import random

    await asyncio.sleep(min(2**attempt, 8) + random.uniform(0, 0.5))
