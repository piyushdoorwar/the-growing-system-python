import logging
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from cadence.domain import (
    Customer,
    PaymentResult,
    Service,
)
from cadence.infra.wrappers import (
    CachingPricing,
    LoggingPaymentGateway,
)


class Gateway:
    async def charge(self, amount, currency, token, idempotency_key=""):  # type: ignore[no-untyped-def]
        return PaymentResult.ok("ch_9")


async def test_decorator_logs_and_delegates(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    gw = LoggingPaymentGateway(Gateway())
    result = await gw.charge(Decimal("40"), "usd", "tok")
    assert result.charge_id == "ch_9"
    assert "charge ok" in caplog.text


class CountingPricing:
    calls = 0

    def price_for(self, service, start, customer):  # type: ignore[no-untyped-def]
        self.calls += 1
        return service.price


def test_proxy_answers_repeat_questions_from_cache() -> None:
    inner = CountingPricing()
    pricing = CachingPricing(inner)
    svc = Service(1, "Cut", "haircut", 45, Decimal("40"))
    who = Customer(1, "a@example.com")
    at = datetime(2027, 3, 6, 10, tzinfo=UTC)
    for _ in range(3):
        pricing.price_for(svc, at, who)
    assert inner.calls == 1
