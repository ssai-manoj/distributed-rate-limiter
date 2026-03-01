import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.asyncio import Redis

from src.algorithms.sliding_window import SlidingWindowCounter
from src.algorithms.token_bucket import TokenBucket
from src.api.routes import router
from src.config.settings import Algorithm, Settings
from src.middleware.rate_limit import RateLimitMiddleware

logger = logging.getLogger("rate_limiter")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    app.state.redis = redis

    if settings.algorithm == Algorithm.TOKEN_BUCKET:
        limiter = TokenBucket(
            redis=redis,
            capacity=settings.default_bucket_capacity,
            refill_rate=settings.default_refill_rate,
            key_prefix=f"{settings.key_prefix}:tb",
        )
        app.state.algorithm_name = "token_bucket"
    else:
        limiter = SlidingWindowCounter(
            redis=redis,
            max_requests=settings.default_rate_limit,
            window_seconds=settings.default_window_seconds,
            key_prefix=f"{settings.key_prefix}:sw",
        )
        app.state.algorithm_name = "sliding_window"

    app.state.limiter = limiter
    logger.info("started with algorithm=%s", app.state.algorithm_name)
    yield

    await redis.aclose()


def create_app(settings=None):
    if settings is None:
        settings = Settings()

    app = FastAPI(
        title="Distributed Rate Limiter",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.include_router(router)

    # middleware needs the limiter from app.state, but that's only set in lifespan.
    # this wrapper defers the lookup until the first request comes in.
    class _DeferredRateLimitMiddleware(RateLimitMiddleware):
        def __init__(self, asgi_app):  # noqa: N803
            super().__init__(asgi_app, limiter=None)  # type: ignore[arg-type]

        async def dispatch(self, request, call_next):
            self._limiter = request.app.state.limiter
            return await super().dispatch(request, call_next)

    app.add_middleware(_DeferredRateLimitMiddleware)

    return app
