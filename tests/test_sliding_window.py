import asyncio

import pytest


@pytest.mark.asyncio
async def test_allows_requests_within_limit(sliding_window):
    for i in range(5):
        result = await sliding_window.allow("user1")
        assert result.allowed, f"Request {i+1} should be allowed"
        assert result.remaining == 5 - i - 1


@pytest.mark.asyncio
async def test_rejects_over_limit(sliding_window):
    for _ in range(5):
        await sliding_window.allow("user1")

    result = await sliding_window.allow("user1")
    assert not result.allowed
    assert result.remaining == 0
    assert result.retry_after is not None


@pytest.mark.asyncio
async def test_window_expiry():
    """Need a short window to test expiry without sleeping forever."""
    import fakeredis.aioredis

    from src.algorithms.sliding_window import SlidingWindowCounter

    redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    sw = SlidingWindowCounter(
        redis=redis,
        max_requests=2,
        window_seconds=1.0,
        key_prefix="test:sw:expiry",
    )

    await sw.allow("user1")
    await sw.allow("user1")

    result = await sw.allow("user1")
    assert not result.allowed

    await asyncio.sleep(1.1)

    result = await sw.allow("user1")
    assert result.allowed


@pytest.mark.asyncio
async def test_separate_keys_independent(sliding_window):
    for _ in range(5):
        await sliding_window.allow("user1")

    result = await sliding_window.allow("user1")
    assert not result.allowed

    result = await sliding_window.allow("user2")
    assert result.allowed


@pytest.mark.asyncio
async def test_reset_clears_window(sliding_window):
    for _ in range(5):
        await sliding_window.allow("user1")

    await sliding_window.reset("user1")

    result = await sliding_window.allow("user1")
    assert result.allowed
    assert result.remaining == 4


@pytest.mark.asyncio
async def test_get_status_does_not_consume(sliding_window):
    await sliding_window.allow("user1")

    status = await sliding_window.get_status("user1")
    assert status.remaining == 4

    status2 = await sliding_window.get_status("user1")
    assert status2.remaining == 4  # unchanged


@pytest.mark.asyncio
async def test_result_metadata(sliding_window):
    result = await sliding_window.allow("user1")
    assert result.limit == 5
    assert result.remaining == 4
    assert result.retry_after is None


@pytest.mark.asyncio
async def test_burst_handling(sliding_window):
    results = [await sliding_window.allow("burst") for _ in range(7)]
    allowed = [r for r in results if r.allowed]
    denied = [r for r in results if not r.allowed]

    assert len(allowed) == 5
    assert len(denied) == 2
