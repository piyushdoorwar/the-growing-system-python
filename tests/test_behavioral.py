from datetime import UTC, datetime
from decimal import Decimal

import pytest

from cadence.application.events import EventBus
from cadence.application.pricing import (
    CorporateRates,
    RulePricing,
    member_discount,
    weekend_surcharge,
)
from cadence.application.reactions import (
    AwardLoyaltyPoints,
)
from cadence.domain import Customer, Service
from cadence.domain.events import BookingConfirmed

CUT = Service(1, "Cut", "haircut", 45, Decimal("40"))
SATURDAY = datetime(2027, 3, 6, 14, tzinfo=UTC)


def test_rules_apply_in_order() -> None:
    member = Customer(1, "m@example.com", is_member=True)
    pricing = RulePricing([weekend_surcharge, member_discount])
    # 40 * 1.20 = 48, then * 0.85 = 40.80
    assert pricing.price_for(CUT, SATURDAY, member) == Decimal("40.80")


def test_corporate_rate_replaces_the_price() -> None:
    acme = Customer(2, "a@acme.test", corporate_id=7)
    rates = CorporateRates({(7, 1): Decimal("30")})
    pricing = RulePricing([weekend_surcharge, rates])
    assert pricing.price_for(CUT, SATURDAY, acme) == Decimal("30.00")


async def test_a_broken_listener_does_not_stop_the_others(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bus = EventBus()

    async def broken(event: object) -> None:
        raise RuntimeError("reporting is down")

    loyalty = AwardLoyaltyPoints()
    bus.subscribe(BookingConfirmed, broken)
    bus.subscribe(BookingConfirmed, loyalty)
    await bus.publish(
        BookingConfirmed(1, 42, 3, SATURDAY)
    )
    assert loyalty.points[42] == 10
    assert "reporting is down" in caplog.text
