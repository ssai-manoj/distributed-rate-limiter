# Distributed Rate Limiter

I kept reading about rate limiting in system design interviews and realized I didn't actually understand how any of it works under the hood. So I built one from scratch to figure it out.

Supports two algorithms:
- **Token bucket** — allows bursts, steady refill rate
- **Sliding window counter** — strict per-window counting, no burst allowance

Both use Redis + Lua scripts for atomicity so it works across multiple app instances.

## How it works

```
Client request
     │
     ▼
┌──────────────┐     ┌──────────────────────────┐
│   FastAPI     │────▶│   Rate Limit Middleware   │
│   (uvicorn)   │     │  extracts client key,     │
└──────────────┘     │  calls Redis via Lua,     │
                      │  sets X-RateLimit-* hdrs  │
                      └────────────┬───────────────┘
                                   │
                      ┌────────────▼───────────────┐
                      │         Redis 7             │
                      │  Token Bucket: HASH/key     │
                      │  Sliding Window: ZSET/key   │
                      └─────────────────────────────┘
```

Client key priority: `X-API-Key` header > `X-Forwarded-For` > client IP.

The tricky part was getting Redis operations to be atomic — if two requests come in at the same time for the same key, you can't just read-then-write or you'll have race conditions. Lua scripts run atomically inside Redis which solves this. Took me a while to get the EVALSHA caching working properly.

## Running it

### Docker Compose

```bash
docker compose up --build
# token bucket on :8000

# both algorithms at once
docker compose --profile full up --build
# token bucket :8000, sliding window :8001
```

### Local dev

```bash
# need Python 3.11+ and Redis on localhost:6379
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

python main.py
# switch algorithm: RL_ALGORITHM=sliding_window python main.py
```

## API

```bash
curl -H "X-API-Key: my-key" http://localhost:8000/api/resource
# check X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset headers

# check your limit without using a token
curl -H "X-API-Key: my-key" http://localhost:8000/api/rate-limit/status

# reset (mostly for testing)
curl -X POST -H "X-API-Key: my-key" http://localhost:8000/api/rate-limit/reset

# health check (not rate limited)
curl http://localhost:8000/health
```

Rate limited response (429):
```json
{"error": "rate_limit_exceeded", "message": "Too many requests", "retry_after": 0.5}
```

## Config

Env vars prefixed with `RL_`:

- `RL_REDIS_URL` — default `redis://localhost:6379/0`
- `RL_ALGORITHM` — `token_bucket` (default) or `sliding_window`
- `RL_DEFAULT_BUCKET_CAPACITY` — max burst, default 100
- `RL_DEFAULT_REFILL_RATE` — tokens/sec, default 10
- `RL_DEFAULT_RATE_LIMIT` — requests per window (sliding window), default 100
- `RL_DEFAULT_WINDOW_SECONDS` — window size, default 60

## Benchmarks

Ran Locust with 50 concurrent users, 30s, against Docker Compose:

```
Type     Name                         # reqs  # fails     Avg   p50   p95   p99   req/s
---------|----------------------------|-------|-----------|-----|-----|-----|-----|------
GET      /api/resource [GET]          22650   12618       1ms   1ms   3ms   9ms    819
POST     /api/resource [POST]          6866    3892       1ms   1ms   3ms   8ms    248
GET      /api/resource [shared]        8767    8391       1ms   1ms   3ms   8ms    317
GET      /api/rate-limit/status        2318    1284       1ms   1ms   3ms  10ms     84
---------|----------------------------|-------|-----------|-----|-----|-----|-----|------
         Aggregated                   40601   26185       1ms   1ms   3ms   9ms   1468
```

The "failures" are all 429s, not actual errors. The shared-key endpoint has 95.7% rejection rate because 10 users fight over one bucket — which is exactly what should happen.

## Tests

```bash
pytest       # 34 tests, ~93% coverage
pytest -v    # verbose
```

## What I learned

- Redis Lua scripts are powerful but debugging them is painful — no print statements, errors are cryptic
- Token bucket is better for APIs where you want to allow short bursts (e.g. page load fetching multiple resources)
- Sliding window is stricter but uses more memory (sorted set grows with requests)
- The `EVALSHA` optimization matters — it caches the script server-side so you're not sending the full Lua source every time
- fakeredis with Lua support (`fakeredis[lua]`) made testing way easier than spinning up a real Redis
