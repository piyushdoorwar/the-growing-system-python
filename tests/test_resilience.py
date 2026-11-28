from datetime import UTC, datetime
from decimal import Decimal

import httpx2
import pytest
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
)

from cadence.application.events import EventBus
from cadence.domain import PaymentResult
from cadence.domain.events import BookingConfirmed
from cadence.infra.outbox import SqlOutbox, relay_once
from cadence.infra.resilience import (
    CircuitBreaker,
    CircuitOpen,
    GuardedGateway,
    RetryingGateway,
)


class Flaky:
    """Fails `failures` times with a network error, then works."""

    def __init__(self, failures: int) -> None:
        self.failures, self.calls = failures, 0
        self.keys: list[str] = []

    async def charge(self, amount, currency, token, idempotency_key=""):  # type: ignore[no-untyped-def]
        self.calls += 1
        self.keys.append(idempotency_key)
        if self.calls <= self.failures:
            raise httpx2.ConnectError("blip")
        return PaymentResult.ok("ch_1")


async def test_retry_survives_blips_with_the_same_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("asyncio.sleep", _no_sleep)
    inner = Flaky(failures=2)
    result = await RetryingGateway(inner).charge(Decimal("40"), "usd", "tok", "booking-9")
    assert result.success and inner.calls == 3
    assert set(inner.keys) == {"booking-9"}  # one key: one charge at Stripe


async def _no_sleep(seconds: float) -> None:
    return None


def test_breaker_opens_then_half_opens() -> None:
    clock = [0.0]
    breaker = CircuitBreaker(threshold=3, cooldown=15, now=lambda: clock[0])
    for _ in range(3):
        breaker.failed()
    assert breaker.state == "open"
    with pytest.raises(CircuitOpen):
        breaker.before_call()
    clock[0] = 15.0
    assert breaker.state == "half-open"
    breaker.failed()  # the trial call failed: open again
    assert breaker.state == "open"
    clock[0] = 30.0
    breaker.succeeded()
    assert breaker.state == "closed"


async def test_guarded_gateway_fails_fast_when_open() -> None:
    breaker = CircuitBreaker(threshold=1)
    gateway = GuardedGateway(Flaky(failures=99), breaker)
    with pytest.raises(httpx2.ConnectError):
        await gateway.charge(Decimal("1"), "usd", "tok")
    with pytest.raises(CircuitOpen):  # no network call this time
        await gateway.charge(Decimal("1"), "usd", "tok")


async def test_outbox_relays_each_event_once(session: AsyncSession) -> None:
    event = BookingConfirmed(1, 2, 3, datetime(2027, 3, 8, 10, tzinfo=UTC))
    await SqlOutbox(session).add(event)
    await session.commit()

    heard: list[object] = []

    async def listen(e: object) -> None:
        heard.append(e)

    bus = EventBus()
    bus.subscribe(BookingConfirmed, listen)
    sessions = async_sessionmaker(session.bind, expire_on_commit=False)  # type: ignore[arg-type]
    assert await relay_once(sessions, bus) == 1
    assert await relay_once(sessions, bus) == 0  # already sent
    assert len(heard) == 1
    assert heard[0].start.tzinfo is not None  # type: ignore[attr-defined]
