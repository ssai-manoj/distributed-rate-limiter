from enum import Enum

from pydantic_settings import BaseSettings


class Algorithm(str, Enum):
    TOKEN_BUCKET = "token_bucket"
    SLIDING_WINDOW = "sliding_window"


class Settings(BaseSettings):
    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Rate limiting defaults
    algorithm: Algorithm = Algorithm.TOKEN_BUCKET
    default_rate_limit: int = 100  # requests per window
    default_window_seconds: float = 60.0  # window size in seconds
    default_refill_rate: float = 10.0  # tokens per second (token bucket)
    default_bucket_capacity: int = 100  # max tokens (token bucket)

    # API
    host: str = "0.0.0.0"
    port: int = 8000
    key_prefix: str = "ratelimit"

    model_config = {"env_prefix": "RL_"}
