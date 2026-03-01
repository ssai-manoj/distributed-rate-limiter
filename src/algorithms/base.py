from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset_after: float  # seconds until the limit resets
    retry_after: float | None = None


class RateLimiter(ABC):

    @abstractmethod
    async def allow(self, key: str) -> RateLimitResult: ...

    @abstractmethod
    async def reset(self, key: str) -> None: ...

    @abstractmethod
    async def get_status(self, key: str) -> RateLimitResult: ...
