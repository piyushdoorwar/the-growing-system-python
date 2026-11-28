from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from cadence.application.booking import BookingRequest
from cadence.application.clock import SystemClock
from cadence.application.commands import (
    CreateBooking,
    Invalid,
    RevenueByLocation,
    validation,
)
from cadence.application.dispatch import (
    Dispatcher,
    Handler,
    NoHandler,
)
from cadence.application.validation import (
    Check,
    SlotInFuture,
)
from cadence.infra.db import (
    BookingRow,
    CustomerRow,
    LocationRow,
    ServiceRow,
)
from cadence.infra.reports import RevenueByLocationHandler


async def test_behaviours_wrap_in_order() -> None:
    calls: list[str] = []

    def tag(name: str) -> Any:
        async def behaviour(message: object, next_: Handler) -> Any:
            calls.append(f"{name} in")
            result = await next_(message)
            calls.append(f"{name} out")
            return result
        return behaviour

    async def handler(message: object) -> str:
        calls.append("handler")
        return "done"

    d = Dispatcher(behaviours=[tag("outer"), tag("inner")])
    d.register(str, handler)
    assert await d.send("hello") == "done"
    assert calls == ["outer in", "inner in", "handler", "inner out", "outer out"]


async def test_unknown_messages_are_refused() -> None:
    with pytest.raises(NoHandler):
        await Dispatcher().send(42)


async def test_validation_behaviour_stops_bad_commands() -> None:
    checks: list[Check] = [SlotInFuture(SystemClock())]
    d = Dispatcher(behaviours=[validation(checks)])

    async def never(message: object) -> None:
        raise AssertionError("handler must not run")

    d.register(CreateBooking, never)
    past = BookingRequest(1, 1, 1, 1, datetime(2020, 1, 1, tzinfo=UTC), "tok")
    with pytest.raises(Invalid):
        await d.send(CreateBooking(past))


async def test_revenue_report_groups_completed_bookings(session: AsyncSession) -> None:
    session.add_all([
        LocationRow(id=1, name="Pune", region="IN", currency="inr"),
        ServiceRow(id=1, name="Cut", kind="haircut", duration_minutes=30, price=Decimal("500")),
        CustomerRow(id=1, name="Asha", email="a@example.com"),
    ])
    march = datetime(2027, 3, 8, 9, tzinfo=UTC)
    for i, status in enumerate(["completed", "completed", "cancelled"]):
        session.add(BookingRow(id=i + 1, customer_id=1, provider_id=7, location_id=1,
                               service_id=1, starts_at=march, ends_at=march,
                               price=Decimal("500"), status=status, charge_id=f"c{i}"))
    await session.commit()
    rows = await RevenueByLocationHandler(session)(RevenueByLocation(2027, 3))
    assert [(r.location, r.service, r.total, r.count) for r in rows] == [
        ("Pune", "Cut", "1000.00", 2)
    ]
