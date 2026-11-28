"""Things that wrap a dependency with the same
shape: decorators and proxies."""

import logging
import time
from datetime import datetime
from decimal import Decimal

from cadence.application.ports import (
    PaymentGateway,
    PricingCalculator,
)
from cadence.domain import (
    Customer,
    PaymentResult,
    Service,
)

log = logging.getLogger("cadence.payments")


class LoggingPaymentGateway:
    """Decorator: adds an audit log, then delegates."""

    def __init__(self, inner: PaymentGateway) -> None:
        self._inner = inner

    async def charge(
        self, amount: Decimal, currency: str,
        card_token: str, idempotency_key: str = "",
    ) -> PaymentResult:
        started = time.perf_counter()
        log.info("charging %s %s", amount, currency)
        result = await self._inner.charge(
            amount, currency, card_token,
            idempotency_key,
        )
        ms = (time.perf_counter() - started) * 1000
        log.info(
            "charge %s in %.0f ms",
            "ok" if result.success else "declined",
            ms,
        )
        return result


class CachingPricing:
    """Proxy: answers from a cache when it can."""

    def __init__(
        self, inner: PricingCalculator,
        max_entries: int = 10_000,
    ) -> None:
        self._inner = inner
        self._cache: dict[tuple[object, ...], Decimal]
        self._cache = {}
        self._max = max_entries

    def price_for(
        self, service: Service, start: datetime,
        customer: Customer,
    ) -> Decimal:
        key = (
            service.id, service.price,
            start.date(), start.hour,
            customer.is_member,
        )
        if (price := self._cache.get(key)) is not None:
            return price
        price = self._inner.price_for(
            service, start, customer
        )
        if len(self._cache) >= self._max:
            self._cache.clear()  # crude, but bounded
        self._cache[key] = price
        return price
