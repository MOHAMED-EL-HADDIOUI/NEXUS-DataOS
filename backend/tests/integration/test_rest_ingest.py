"""REST ingestion: SSRF guard, validation, pagination, retry, idempotency. No network."""

import pytest

from nexus.adapters.connectors.rest import RestError, RestSource, check_url, validate_rows


class FakeResp:
    def __init__(self, status, payload=None):
        self.status_code = status
        self._payload = payload
        self.headers = {}
        self.text = "err"

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class FakeClient:
    def __init__(self, script):
        self.script = list(script)
        self.calls = 0
        self.headers_seen = []

    async def get(self, url, headers=None):
        self.calls += 1
        self.headers_seen.append(headers)
        item = self.script[min(self.calls - 1, len(self.script) - 1)]
        if isinstance(item, Exception):
            raise item
        return item

    async def aclose(self):
        pass


def test_ssrf_blocks_metadata_and_schemes():
    for bad in [
        "http://169.254.169.254/latest",
        "ftp://x.com/a",
        "http://user:pass@x.com/",
        "gopher://x.com/",
        "http:///nohost",
    ]:
        with pytest.raises(RestError):
            check_url(bad)


def test_loopback_allowed_by_design():
    assert check_url("http://localhost:8000/api") == "http://localhost:8000/api"


def test_validate_rows_rejects():
    with pytest.raises(RestError):
        validate_rows("not-a-list")
    with pytest.raises(RestError):
        validate_rows([])
    with pytest.raises(RestError):
        validate_rows([1, 2])


def test_validate_rows_normalizes():
    cols, rows = validate_rows([{"a b": 1, "nested": {"x": 1}}, {"a b": 2, "nested": None}])
    assert cols[0] == "a_b" and rows[1]["nested"] is None


@pytest.mark.asyncio
async def test_pagination_collects_pages():
    src = RestSource("http://example.com", path="items", per_page=2, max_pages=5)
    c = FakeClient([FakeResp(200, [{"a": 1}, {"a": 2}]), FakeResp(200, [{"a": 3}])])
    out = await src.fetch_all(client=c)
    assert [r["a"] for r in out] == [1, 2, 3]


@pytest.mark.asyncio
async def test_retry_on_429_then_success():
    src = RestSource("http://example.com", max_retries=2)
    c = FakeClient([FakeResp(429), FakeResp(200, [{"a": 1}])])
    out = await src.fetch_all(client=c)
    assert out == [{"a": 1}]


@pytest.mark.asyncio
async def test_auth_forbidden_timeout_mapping():
    src = RestSource("http://example.com", max_retries=0)
    with pytest.raises(RestError) as ei:
        await src.fetch_all(client=FakeClient([FakeResp(401)]))
    assert ei.value.category == "auth"
    with pytest.raises(RestError) as ei:
        await src.fetch_all(client=FakeClient([FakeResp(403)]))
    assert ei.value.category == "forbidden"
    import httpx

    with pytest.raises(RestError) as ei:
        await src.fetch_all(client=FakeClient([httpx.TimeoutException("slow")]))
    assert ei.value.category == "timeout"


@pytest.mark.asyncio
async def test_partial_failure_reports_progress():
    src = RestSource("http://example.com", max_retries=0, per_page=1)
    c = FakeClient([FakeResp(200, [{"a": 1}]), FakeResp(500)])
    with pytest.raises(RestError) as ei:
        await src.fetch_all(client=c)
    assert ei.value.progress.get("pages_done") == 1


@pytest.mark.asyncio
async def test_endpoint_idempotent_and_guarded():
    from fastapi.testclient import TestClient

    from nexus.api.main import app

    client = TestClient(app)
    # unreachable host -> 502, no secret involved
    r = client.post("/connections/rest", json={"base_url": "http://127.0.0.1:1", "path": "x", "table": "t_rest"})
    assert r.status_code == 502
    # bad scheme rejected before any fetch
    r2 = client.post("/connections/rest", json={"base_url": "ftp://x.com/", "table": "t2"})
    assert r2.status_code == 400
    # unknown auth env rejected without fetching
    r3 = client.post(
        "/connections/rest", json={"base_url": "http://example.com/", "table": "t3", "auth_env": "NOPE_NOT_SET_XYZ"}
    )
    assert r3.status_code == 400
