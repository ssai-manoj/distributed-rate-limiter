"""
Quick local benchmark — uses fakeredis so no Redis server needed.
Run: PYTHONPATH=. python scripts/run_benchmark.py
"""

import asyncio
import statistics
import time

import fakeredis.aioredis
from httpx import ASGITransport, AsyncClient

from src.algorithms.sliding_window import SlidingWindowCounter
from src.algorithms.token_bucket import TokenBucket
from src.app import create_app
from src.config.settings import Algorithm, Settings


async def bench_algorithm(name, limiter, total=5000):
    keys = [f"user-{i % 200}" for i in range(total)]

    start = time.perf_counter()
    results = []
    for key in keys:
        r = await limiter.allow(key)
        results.append(r.allowed)
    elapsed = time.perf_counter() - start

    allowed = sum(1 for r in results if r)
    denied = total - allowed
    rps = total / elapsed

    print(f"\n  {name} — Raw Algorithm")
    print(f"  {total} requests, {allowed} allowed, {denied} denied")
    print(f"  {elapsed * 1000:.0f}ms total, {rps:,.0f} req/s, {elapsed / total * 1_000_000:.0f}us avg")


async def bench_api(name, app, total=2000, concurrency=50):
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        latencies = []
        counts = {"200": 0, "429": 0}
        sem = asyncio.Semaphore(concurrency)

        async def req(i):
            async with sem:
                key = f"api-bench-{i % 200}"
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
        p99 = latencies[int(len(latencies) * 0.99)]

        print(f"\n  {name} — Full API ({total} reqs, {concurrency} concurrent)")
        print(f"  {wall * 1000:.0f}ms wall, {total / wall:,.0f} req/s")
        print(f"  200: {counts['200']}, 429: {counts['429']}")
        print(f"  p50={p50:.1f}ms  p95={p95:.1f}ms  p99={p99:.1f}ms")


async def main():
    print("Local benchmark (fakeredis)\n")

    redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    tb = TokenBucket(redis=redis, capacity=100, refill_rate=10.0, key_prefix="bench:tb")
    await bench_algorithm("Token Bucket", tb, total=10_000)

    redis2 = fakeredis.aioredis.FakeRedis(decode_responses=True)
    sw = SlidingWindowCounter(redis=redis2, max_requests=100, window_seconds=60.0, key_prefix="bench:sw")
    await bench_algorithm("Sliding Window", sw, total=10_000)

    # full api benchmarks
    for algo, cls, prefix, kw in [
        (Algorithm.TOKEN_BUCKET, TokenBucket, "ratelimit:tb", {"capacity": 100, "refill_rate": 10.0}),
        (Algorithm.SLIDING_WINDOW, SlidingWindowCounter, "ratelimit:sw", {"max_requests": 100, "window_seconds": 60.0}),
    ]:
        r = fakeredis.aioredis.FakeRedis(decode_responses=True)
        settings = Settings(algorithm=algo)
        app = create_app(settings)
        app.state.redis = r
        app.state.limiter = cls(redis=r, key_prefix=prefix, **kw)
        app.state.algorithm_name = algo.value
        await bench_api(algo.value, app, total=3000, concurrency=50)

    print("\ndone")


if __name__ == "__main__":
    asyncio.run(main())
