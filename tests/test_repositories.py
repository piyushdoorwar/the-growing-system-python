from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.ext.asyncio import AsyncSession

from cadence.domain import Booking, Money, TimeSlot
from cadence.infra.db import (
    BookingRow,
    CustomerRow,
    LocationRow,
    ServiceRow,
)
from cadence.infra.repositories import (
    SqlBookingRepository,
)

NINE = datetime(2027, 3, 8, 9, tzinfo=UTC)


async def seed(session: AsyncSession, n: int) -> None:
    session.add(LocationRow(id=1, name="Pune", region="IN", currency="inr"))
    session.add(ServiceRow(id=1, name="Cut", kind="haircut",
                           duration_minutes=30, price=Decimal("40")))
    repo = SqlBookingRepository(session)
    for i in range(n):
        session.add(CustomerRow(id=i + 1, name=f"Customer {i + 1}",
                                email=f"c{i + 1}@example.com"))
        start = NINE + timedelta(minutes=30 * i)
        await repo.add(Booking(
            customer_id=i + 1, provider_id=7, location_id=1, service_id=1,
            slot=TimeSlot(start, start + timedelta(minutes=30)),
            price=Money(Decimal("40"), "usd"),
        ))
    await session.commit()


async def test_overlap_rule(session: AsyncSession) -> None:
    await seed(session, 1)  # 09:00-09:30 for provider 7
    repo = SqlBookingRepository(session)
    half = timedelta(minutes=30)
    assert await repo.has_overlap(7, NINE + half / 2, NINE + half * 2)
    assert not await repo.has_overlap(7, NINE + half, NINE + half * 2)
    assert not await repo.has_overlap(8, NINE, NINE + half)


async def test_lazy_loading_is_refused(session: AsyncSession) -> None:
    await seed(session, 3)
    rows = (await session.scalars(select(BookingRow))).all()
    with pytest.raises(InvalidRequestError):
        rows[0].customer  # noqa: B018 - lazy="raise"


async def test_schedule_is_one_query(session: AsyncSession) -> None:
    await seed(session, 80)
    statements: list[str] = []
    sync_engine = session.bind.sync_engine  # type: ignore[union-attr]

    @event.listens_for(sync_engine, "before_cursor_execute")
    def count(conn, cursor, statement, *args):  # type: ignore[no-untyped-def]
        statements.append(statement)

    rows = await SqlBookingRepository(session).schedule_for(7, date(2027, 3, 8))
    assert len(rows) == 30  # 09:00 to 23:30, 30-minute slots
    assert rows[0].customer_name == "Customer 1"
    assert len(statements) == 1


async def test_round_trip_and_confirm(session: AsyncSession) -> None:
    await seed(session, 1)
    repo = SqlBookingRepository(session)
    booking = await repo.get(1)
    assert booking.price == Money(Decimal("40.00"), "USD")
    booking.confirm("ch_77")
    await repo.save(booking)
    await session.commit()
    again = await SqlBookingRepository(session).get(1)
    assert again.status == "confirmed" and again.charge_id == "ch_77"
