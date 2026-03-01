import pytest
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(tb_app):
    async with AsyncClient(
        transport=ASGITransport(app=tb_app), base_url="http://test"
    ) as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["algorithm"] == "token_bucket"


@pytest.mark.asyncio
async def test_get_resource(tb_app):
    async with AsyncClient(
        transport=ASGITransport(app=tb_app), base_url="http://test"
    ) as client:
        resp = await client.get("/api/resource")
    assert resp.status_code == 200
    assert resp.json()["message"]
    assert "X-RateLimit-Limit" in resp.headers
    assert "X-RateLimit-Remaining" in resp.headers
    assert "X-RateLimit-Reset" in resp.headers


@pytest.mark.asyncio
async def test_post_resource(tb_app):
    async with AsyncClient(
        transport=ASGITransport(app=tb_app), base_url="http://test"
    ) as client:
        resp = await client.post("/api/resource")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_rate_limit_enforcement_token_bucket(tb_app):
    async with AsyncClient(
        transport=ASGITransport(app=tb_app), base_url="http://test"
    ) as client:
        for _ in range(5):
            resp = await client.get("/api/resource")
            assert resp.status_code == 200

        # 6th request should be blocked
        resp = await client.get("/api/resource")
        assert resp.status_code == 429
        assert resp.json()["error"] == "rate_limit_exceeded"
        assert "Retry-After" in resp.headers


@pytest.mark.asyncio
async def test_rate_limit_enforcement_sliding_window(sw_app):
    async with AsyncClient(
        transport=ASGITransport(app=sw_app), base_url="http://test"
    ) as client:
        for _ in range(5):
            resp = await client.get("/api/resource")
            assert resp.status_code == 200

        resp = await client.get("/api/resource")
        assert resp.status_code == 429


@pytest.mark.asyncio
async def test_rate_limit_headers_decrease(tb_app):
    async with AsyncClient(
        transport=ASGITransport(app=tb_app), base_url="http://test"
    ) as client:
        resp1 = await client.get("/api/resource")
        resp2 = await client.get("/api/resource")

    remaining1 = int(resp1.headers["X-RateLimit-Remaining"])
    remaining2 = int(resp2.headers["X-RateLimit-Remaining"])
    assert remaining2 < remaining1


@pytest.mark.asyncio
async def test_rate_limit_status_endpoint(tb_app):
    async with AsyncClient(
        transport=ASGITransport(app=tb_app), base_url="http://test"
    ) as client:
        resp = await client.get("/api/rate-limit/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "limit" in data
    assert "remaining" in data


@pytest.mark.asyncio
async def test_rate_limit_reset_endpoint(tb_app):
    async with AsyncClient(
        transport=ASGITransport(app=tb_app), base_url="http://test"
    ) as client:
        for _ in range(5):
            await client.get("/api/resource")

        resp = await client.get("/api/resource")
        assert resp.status_code == 429

        # use a different key for the reset call so it doesn't get blocked itself
        resp = await client.post(
            "/api/rate-limit/reset",
            headers={"X-API-Key": "admin"},
        )
        assert resp.status_code == 200

        resp = await client.get(
            "/api/resource",
            headers={"X-API-Key": "admin"},
        )
        assert resp.status_code == 200


@pytest.mark.asyncio
async def test_health_exempt_from_rate_limit(tb_app):
    async with AsyncClient(
        transport=ASGITransport(app=tb_app), base_url="http://test"
    ) as client:
        # drain the bucket
        for _ in range(5):
            await client.get("/api/resource")

        # health should still work
        resp = await client.get("/health")
        assert resp.status_code == 200


@pytest.mark.asyncio
async def test_api_key_header_used_for_key(tb_app):
    async with AsyncClient(
        transport=ASGITransport(app=tb_app), base_url="http://test"
    ) as client:
        for _ in range(5):
            await client.get("/api/resource")
        resp = await client.get("/api/resource")
        assert resp.status_code == 429

        # different API key → different bucket
        resp = await client.get("/api/resource", headers={"X-API-Key": "premium-key"})
        assert resp.status_code == 200
