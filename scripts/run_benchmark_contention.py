"""
Same as run_benchmark.py but with shared keys to show rate limiting kicking in.
Run: PYTHONPATH=. python scripts/run_benchmark_contention.py
"""

import asyncio
import statistics
import time

import fakeredis.aioredis
from httpx import ASGITransport, AsyncClient

from src.algorithms.token_bucket import TokenBucket
from src.algorithms.sliding_window import SlidingWindowCounter
from src.app import create_app
from src.config.settings import Algorithm, Settings


async def bench_contention(name, app, total=2000, concurrency=50, num_keys=10):
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        latencies = []
        counts = {"200": 0, "429": 0}
        sem = asyncio.Semaphore(concurrency)

        async def req(i):
            async with sem:
                key = f"hotkey-{i % num_keys}"
                start = time.perf_counter()
                resp = await client.get("/api/resource", headers={"X-API-Key": key})
                latencies.append((time.perf_counter() - start) * 1000)
                code = str(resp.status_code)
                if code in counts:
                    counts[code] += 1

        wall_start = time.perf_counter()
        await asyncio.gather(*[req(i) for i in range(total)])
        wall = time.perf_counter() - wall_start

        latencies.sort()
        p50 = statistics.median(latencies)
        p95 = latencies[int(len(latencies) * 0.95)]

        print(f"\n  {name} ({total} reqs, {num_keys} shared keys, limit=20)")
        print(f"  {wall * 1000:.0f}ms wall, {total / wall:,.0f} req/s")
        print(f"  200: {counts['200']}, 429: {counts['429']} ({counts['429'] / total * 100:.0f}% rejected)")
        print(f"  p50={p50:.1f}ms  p95={p95:.1f}ms")


async def main():
    print("Contention benchmark (shared keys, rate limits enforced)\n")

    # token bucket: 20 capacity, 5/s refill
    r1 = fakeredis.aioredis.FakeRedis(decode_responses=True)
    app1 = create_app(Settings(algorithm=Algorithm.TOKEN_BUCKET))
    app1.state.redis = r1
    app1.state.limiter = TokenBucket(redis=r1, capacity=20, refill_rate=5.0, key_prefix="ratelimit:tb")
    app1.state.algorithm_name = "token_bucket"
    await bench_contention("Token Bucket", app1)

    # sliding window: 20 req / 10s
    r2 = fakeredis.aioredis.FakeRedis(decode_responses=True)
    app2 = create_app(Settings(algorithm=Algorithm.SLIDING_WINDOW))
    app2.state.redis = r2
    app2.state.limiter = SlidingWindowCounter(redis=r2, max_requests=20, window_seconds=10.0, key_prefix="ratelimit:sw")
    app2.state.algorithm_name = "sliding_window"
    await bench_contention("Sliding Window", app2)


if __name__ == "__main__":
    asyncio.run(main())
