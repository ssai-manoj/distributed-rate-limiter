import time
import uuid
from pathlib import Path

from redis.asyncio import Redis

from src.algorithms.base import RateLimiter, RateLimitResult

LUA_DIR = Path(__file__).resolve().parent.parent.parent / "lua"


class SlidingWindowCounter(RateLimiter):

    def __init__(self, redis: Redis, max_requests=100, window_seconds=60.0, key_prefix="ratelimit:sw"):
        self._redis = redis
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._key_prefix = key_prefix
        self._allow_script = None
        self._status_script = None

    def _make_key(self, key):
        return f"{self._key_prefix}:{key}"

    async def _load_scripts(self):
        if self._allow_script is None:
            self._allow_script = self._redis.register_script(
                (LUA_DIR / "sliding_window.lua").read_text()
            )
        if self._status_script is None:
            self._status_script = self._redis.register_script(
                (LUA_DIR / "sliding_window_status.lua").read_text()
            )

    async def allow(self, key: str) -> RateLimitResult:
        await self._load_scripts()
        now = time.time()
        # uuid to avoid collisions when multiple requests have same timestamp
        request_id = f"{now}:{uuid.uuid4().hex[:8]}"
        result = await self._allow_script(
            keys=[self._make_key(key)],
            args=[self._window_seconds, self._max_requests, now, request_id],
        )
        allowed = bool(result[0])
        remaining = int(result[1])
        reset_after = int(result[2]) / 1000.0

        return RateLimitResult(
            allowed=allowed,
            limit=self._max_requests,
            remaining=remaining,
            reset_after=reset_after,
            retry_after=None if allowed else reset_after,
        )

    async def reset(self, key: str) -> None:
        await self._redis.delete(self._make_key(key))

    async def get_status(self, key: str) -> RateLimitResult:
        await self._load_scripts()
        now = time.time()
        result = await self._status_script(
            keys=[self._make_key(key)],
            args=[self._window_seconds, self._max_requests, now],
        )
        allowed = bool(result[0])
        remaining = int(result[1])
        reset_after = int(result[2]) / 1000.0

        return RateLimitResult(
            allowed=allowed,
            limit=self._max_requests,
            remaining=remaining,
            reset_after=reset_after,
            retry_after=None if allowed else reset_after,
        )
