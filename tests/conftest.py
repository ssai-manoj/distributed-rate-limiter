import pytest
import fakeredis.aioredis

from src.algorithms.sliding_window import SlidingWindowCounter
from src.algorithms.token_bucket import TokenBucket
from src.app import create_app
from src.config.settings import Algorithm, Settings


@pytest.fixture
def fake_redis():
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


@pytest.fixture
def token_bucket(fake_redis):
    return TokenBucket(
        redis=fake_redis,
        capacity=5,
        refill_rate=2.0,
        key_prefix="test:tb",
    )


@pytest.fixture
def sliding_window(fake_redis):
    return SlidingWindowCounter(
        redis=fake_redis,
        max_requests=5,
        window_seconds=10.0,
        key_prefix="test:sw",
    )


@pytest.fixture
def tb_settings():
    return Settings(
        redis_url="redis://localhost:6379/0",
        algorithm=Algorithm.TOKEN_BUCKET,
        default_bucket_capacity=5,
        default_refill_rate=2.0,
        default_rate_limit=5,
        default_window_seconds=10.0,
    )


@pytest.fixture
def sw_settings():
    return Settings(
        redis_url="redis://localhost:6379/0",
        algorithm=Algorithm.SLIDING_WINDOW,
        default_rate_limit=5,
        default_window_seconds=10.0,
        default_bucket_capacity=5,
        default_refill_rate=2.0,
    )


@pytest.fixture
def tb_app(tb_settings, fake_redis, token_bucket):
    app = create_app(tb_settings)
    app.state.redis = fake_redis
    app.state.limiter = token_bucket
    app.state.algorithm_name = "token_bucket"
    return app


@pytest.fixture
def sw_app(sw_settings, fake_redis, sliding_window):
    app = create_app(sw_settings)
    app.state.redis = fake_redis
    app.state.limiter = sliding_window
    app.state.algorithm_name = "sliding_window"
    return app
