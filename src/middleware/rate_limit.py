from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from src.algorithms.base import RateLimiter


def _get_client_key(request: Request):
    # priority: api key > forwarded-for > client ip
    api_key = request.headers.get("x-api-key")
    if api_key:
        return f"apikey:{api_key}"

    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return f"ip:{forwarded.split(',')[0].strip()}"

    client = request.client
    host = client.host if client else "unknown"
    return f"ip:{host}"


class RateLimitMiddleware(BaseHTTPMiddleware):

    EXEMPT_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}

    def __init__(self, app, limiter: RateLimiter):  # noqa: N803
        super().__init__(app)
        self._limiter = limiter

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        key = _get_client_key(request)
        result = await self._limiter.allow(key)

        if not result.allowed:
            response = JSONResponse(
                status_code=429,
                content={
                    "error": "rate_limit_exceeded",
                    "message": "Too many requests",
                    "retry_after": result.retry_after,
                },
            )
        else:
            response = await call_next(request)

        # TODO: maybe add X-RateLimit-Policy header with algorithm name?
        response.headers["X-RateLimit-Limit"] = str(result.limit)
        response.headers["X-RateLimit-Remaining"] = str(result.remaining)
        response.headers["X-RateLimit-Reset"] = str(int(result.reset_after))
        if result.retry_after is not None:
            response.headers["Retry-After"] = str(int(result.retry_after) + 1)

        return response
