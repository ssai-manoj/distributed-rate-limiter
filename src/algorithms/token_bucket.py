import time
from pathlib import Path

from redis.asyncio import Redis

from src.algorithms.base import RateLimiter, RateLimitResult

LUA_DIR = Path(__file__).resolve().parent.parent.parent / "lua"


class TokenBucket(RateLimiter):
    """Tokens refill at a steady rate up to capacity. Each request takes one token."""

    def __init__(self, redis: Redis, capacity=100, refill_rate=10.0, key_prefix="ratelimit:tb"):
        self._redis = redis
        self._capacity = capacity
        self._refill_rate = refill_rate
        self._key_prefix = key_prefix
        self._allow_script = None
        self._status_script = None

    def _make_key(self, key):
        return f"{self._key_prefix}:{key}"

    async def _load_scripts(self):
        if self._allow_script is None:
            self._allow_script = self._redis.register_script(
                (LUA_DIR / "token_bucket.lua").read_text()
            )
        if self._status_script is None:
            self._status_script = self._redis.register_script(
                (LUA_DIR / "token_bucket_status.lua").read_text()
            )

    async def allow(self, key: str) -> RateLimitResult:
        await self._load_scripts()
        now = time.time()
        result = await self._allow_script(
            keys=[self._make_key(key)],
            args=[self._capacity, self._refill_rate, now, 1],
        )
        allowed = bool(result[0])
        remaining = int(result[1])
        reset_after = int(result[2]) / 1000.0

        return RateLimitResult(
            allowed=allowed,
            limit=self._capacity,
            remaining=remaining,
            reset_after=reset_after,
            retry_after=None if allowed else (1.0 / self._refill_rate if self._refill_rate > 0 else reset_after),
        )

    async def reset(self, key: str) -> None:
        await self._redis.delete(self._make_key(key))

    async def get_status(self, key: str) -> RateLimitResult:
        await self._load_scripts()
        now = time.time()
        result = await self._status_script(
            keys=[self._make_key(key)],
            args=[self._capacity, self._refill_rate, now],
        )
        allowed = bool(result[0])
        remaining = int(result[1])
        reset_after = int(result[2]) / 1000.0

        return RateLimitResult(
            allowed=allowed,
            limit=self._capacity,
            remaining=remaining,
            reset_after=reset_after,
            retry_after=None if allowed else (1.0 / self._refill_rate),
        )
