from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from cadence.application.messages import MessageBuilder
from cadence.application.regions import (
    GatewayFactory,
    UnsupportedRegion,
)
from cadence.domain import (
    Booking,
    Money,
    PaymentResult,
    TimeSlot,
)


class Fake:
    async def charge(self, *args: object) -> PaymentResult:
        return PaymentResult.ok("ch_1")


def test_factory_picks_by_region() -> None:
    fake = Fake()
    factory = GatewayFactory({"IN": lambda: fake})
    assert factory.for_region("IN") is fake
    with pytest.raises(UnsupportedRegion):
        factory.for_region("FR")


def test_builder_refuses_a_backwards_invite() -> None:
    start = datetime(2027, 3, 6, 10, tzinfo=UTC)
    with pytest.raises(ValueError):
        MessageBuilder().with_calendar_invite(start, start)


def test_copy_for_date_keeps_time_and_length() -> None:
    first = Booking(
        customer_id=1, provider_id=2, location_id=1, service_id=3,
        slot=TimeSlot(datetime(2027, 3, 6, 10, 30, tzinfo=UTC),
                      datetime(2027, 3, 6, 11, 15, tzinfo=UTC)),
        price=Money(Decimal("40"), "usd"),
    )
    next_week = first.copy_for_date(date(2027, 3, 13))
    assert next_week.slot.start.hour == 10
    assert next_week.slot.end - next_week.slot.start == timedelta(minutes=45)
    assert next_week.id is None and next_week.charge_id == ""
    assert first.slot.start.day == 6  # original untouched
