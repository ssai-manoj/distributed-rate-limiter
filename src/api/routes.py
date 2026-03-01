from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from src.algorithms.base import RateLimiter

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    algorithm: str
    redis: str


class RateLimitStatusResponse(BaseModel):
    key: str
    allowed: bool
    limit: int
    remaining: int
    reset_after: float
    retry_after: float | None


class MessageResponse(BaseModel):
    message: str


def get_limiter(request: Request):
    return request.app.state.limiter


@router.get("/health", response_model=HealthResponse, tags=["ops"])
async def health(request: Request):
    redis_status = "unknown"
    try:
        redis = request.app.state.redis
        await redis.ping()
        redis_status = "connected"
    except Exception:
        redis_status = "disconnected"

    return HealthResponse(
        status="ok",
        algorithm=request.app.state.algorithm_name,
        redis=redis_status,
    )


@router.get("/api/resource", response_model=MessageResponse, tags=["demo"])
async def get_resource():
    return MessageResponse(message="Here is your resource. This request was allowed.")


@router.post("/api/resource", response_model=MessageResponse, tags=["demo"])
async def create_resource():
    return MessageResponse(message="Resource created successfully.")


@router.get("/api/rate-limit/status", response_model=RateLimitStatusResponse, tags=["rate-limit"])
async def rate_limit_status(request: Request, limiter: RateLimiter = Depends(get_limiter)):
    """Check current limit without consuming a token."""
    from src.middleware.rate_limit import _get_client_key

    key = _get_client_key(request)
    result = await limiter.get_status(key)
    return RateLimitStatusResponse(
        key=key,
        allowed=result.allowed,
        limit=result.limit,
        remaining=result.remaining,
        reset_after=result.reset_after,
        retry_after=result.retry_after,
    )


@router.post("/api/rate-limit/reset", response_model=MessageResponse, tags=["rate-limit"])
async def rate_limit_reset(request: Request, limiter: RateLimiter = Depends(get_limiter)):
    from src.middleware.rate_limit import _get_client_key

    key = _get_client_key(request)
    await limiter.reset(key)
    return MessageResponse(message=f"Rate limit reset for {key}.")
