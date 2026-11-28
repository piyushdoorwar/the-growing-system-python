"""Retries, a circuit breaker and a bulkhead,
wrapped around a gateway (Decorators again)."""

import asyncio
import time
from collections.abc import Callable
from decimal import Decimal

import httpx2
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from cadence.application.ports import PaymentGateway
from cadence.domain import PaymentResult


class RetryingGateway:
    """Retries network blips: 1 s, 2 s, 4 s, with
    jitter. Safe only because every charge carries
    an idempotency key."""

    def __init__(
        self, inner: PaymentGateway, attempts: int = 3
    ) -> None:
        self._inner = inner
        self._attempts = attempts

    async def charge(
        self, amount: Decimal, currency: str,
        card_token: str, idempotency_key: str = "",
    ) -> PaymentResult:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self._attempts),
            wait=wait_exponential_jitter(
                initial=1, max=8
            ),
            retry=retry_if_exception_type(
                httpx2.TransportError
            ),
            reraise=True,
        ):
            with attempt:
                return await self._inner.charge(
                    amount, currency, card_token,
                    idempotency_key,
                )
        raise AssertionError("unreachable")


class CircuitOpen(Exception):
    pass


class CircuitBreaker:
    """Closed: calls go through. After `threshold`
    failures in a row: open, fail fast. After
    `cooldown` seconds: let one trial call through."""

    def __init__(
        self,
        threshold: int = 5,
        cooldown: float = 15.0,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._threshold = threshold
        self._cooldown = cooldown
        self._now = now
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> str:
        if self._opened_at is None:
            return "closed"
        waited = self._now() - self._opened_at
        if waited >= self._cooldown:
            return "half-open"
        return "open"

    def before_call(self) -> None:
        if self.state == "open":
            raise CircuitOpen("failing fast")

    def succeeded(self) -> None:
        self._failures = 0
        self._opened_at = None

    def failed(self) -> None:
        self._failures += 1
        if (
            self.state == "half-open"
            or self._failures >= self._threshold
        ):
            self._opened_at = self._now()


class GuardedGateway:
    """Breaker plus bulkhead plus timeout."""

    def __init__(
        self,
        inner: PaymentGateway,
        breaker: CircuitBreaker,
        max_in_flight: int = 20,
        timeout: float = 10.0,
    ) -> None:
        self._inner = inner
        self._breaker = breaker
        self._bulkhead = asyncio.Semaphore(max_in_flight)
        self._timeout = timeout

    async def charge(
        self, amount: Decimal, currency: str,
        card_token: str, idempotency_key: str = "",
    ) -> PaymentResult:
        self._breaker.before_call()
        async with self._bulkhead:
            try:
                async with asyncio.timeout(self._timeout):
                    result = await self._inner.charge(
                        amount, currency, card_token,
                        idempotency_key,
                    )
            except Exception:
                self._breaker.failed()
                raise
        self._breaker.succeeded()
        return result
