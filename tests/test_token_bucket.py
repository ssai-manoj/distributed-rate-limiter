import asyncio

import pytest


@pytest.mark.asyncio
async def test_allows_requests_within_capacity(token_bucket):
    for i in range(5):
        result = await token_bucket.allow("user1")
        assert result.allowed, f"Request {i+1} should be allowed"
        assert result.remaining == 5 - i - 1


@pytest.mark.asyncio
async def test_rejects_when_bucket_empty(token_bucket):
    for _ in range(5):
        await token_bucket.allow("user1")

    result = await token_bucket.allow("user1")
    assert not result.allowed
    assert result.remaining == 0
    assert result.retry_after is not None
    assert result.retry_after > 0


@pytest.mark.asyncio
async def test_refill_over_time(token_bucket):
    for _ in range(5):
        await token_bucket.allow("user1")

    # refill_rate=2.0 → 1 token per 0.5s
    await asyncio.sleep(0.6)

    result = await token_bucket.allow("user1")
    assert result.allowed


@pytest.mark.asyncio
async def test_separate_keys_are_independent(token_bucket):
    for _ in range(5):
        await token_bucket.allow("user1")

    result = await token_bucket.allow("user1")
    assert not result.allowed

    # user2 should still have tokens
    result = await token_bucket.allow("user2")
    assert result.allowed
    assert result.remaining == 4


@pytest.mark.asyncio
async def test_reset_restores_capacity(token_bucket):
    for _ in range(5):
        await token_bucket.allow("user1")

    await token_bucket.reset("user1")

    result = await token_bucket.allow("user1")
    assert result.allowed
    assert result.remaining == 4


@pytest.mark.asyncio
async def test_get_status_does_not_consume(token_bucket):
    status1 = await token_bucket.get_status("user1")
    assert status1.remaining == 5

    status2 = await token_bucket.get_status("user1")
    assert status2.remaining == 5


@pytest.mark.asyncio
async def test_result_metadata(token_bucket):
    result = await token_bucket.allow("user1")
    assert result.limit == 5
    assert result.remaining == 4
    assert result.reset_after >= 0
    assert result.retry_after is None  # allowed → no retry


@pytest.mark.asyncio
async def test_burst_handling(token_bucket):
    results = [await token_bucket.allow("burst") for _ in range(7)]
    allowed = [r for r in results if r.allowed]
    denied = [r for r in results if not r.allowed]

    assert len(allowed) == 5
    assert len(denied) == 2
