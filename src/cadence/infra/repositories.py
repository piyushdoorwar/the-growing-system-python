"""Repositories over an AsyncSession."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
)

from cadence.application.ports import SlotTaken
from cadence.domain import (
    Booking,
    Customer,
    Location,
    Money,
    Service,
    TimeSlot,
)
from cadence.domain.lifecycle import BookingStatus
from cadence.infra.db import (
    BookingRow,
    CustomerRow,
    LocationRow,
    ServiceRow,
)


@dataclass(frozen=True, slots=True)
class ScheduleRow:
    booking_id: int
    start: datetime
    customer_name: str


def _utc(moment: datetime) -> datetime:
    """PostgreSQL keeps the time zone; SQLite (in
    the tests) drops it. Everything is stored UTC."""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment


class SqlBookingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._rows: dict[int, BookingRow] = {}

    async def add(self, booking: Booking) -> None:
        row = BookingRow(
            customer_id=booking.customer_id,
            provider_id=booking.provider_id,
            location_id=booking.location_id,
            service_id=booking.service_id,
            starts_at=booking.slot.start,
            ends_at=booking.slot.end,
            price=booking.price.amount,
            currency=booking.price.currency,
            status=booking.status.value,
            charge_id=booking.charge_id,
        )
        self._session.add(row)  # staged, not saved
        try:
            await self._session.flush()  # get the id
        except IntegrityError as e:
            # the exclusion constraint said no
            await self._session.rollback()
            raise SlotTaken() from e
        booking.saved_as(row.id)
        self._rows[row.id] = row

    async def save(self, booking: Booking) -> None:
        assert booking.id is not None
        row = self._rows.get(booking.id)
        if row is None:
            row = await self._session.get_one(
                BookingRow, booking.id
            )
        row.status = booking.status.value
        row.charge_id = booking.charge_id
        row.ends_at = booking.slot.end
        row.price = booking.price.amount
        await self._session.flush()  # version check

    async def get(self, booking_id: int) -> Booking:
        row = await self._session.get_one(
            BookingRow, booking_id
        )
        self._rows[row.id] = row
        return Booking(
            id=row.id,
            customer_id=row.customer_id,
            provider_id=row.provider_id,
            location_id=row.location_id,
            service_id=row.service_id,
            slot=TimeSlot(
                _utc(row.starts_at), _utc(row.ends_at)
            ),
            price=Money(row.price, row.currency),
            status=BookingStatus(row.status),
            charge_id=row.charge_id,
        )

    async def has_overlap(
        self, provider_id: int, start: datetime,
        end: datetime,
    ) -> bool:
        b = BookingRow
        query = select(
            exists().where(
                b.provider_id == provider_id,
                b.status != "cancelled",
                b.starts_at < end,
                b.ends_at > start,
            )
        )
        return bool(await self._session.scalar(query))

    async def schedule_for(
        self, provider_id: int, day: date
    ) -> list[ScheduleRow]:
        """One query, shaped for the schedule screen."""
        b, c = BookingRow, CustomerRow
        start = datetime.combine(day, time(), UTC)
        query = (
            select(b.id, b.starts_at, c.name)
            .join(b.customer)
            .where(
                b.provider_id == provider_id,
                b.starts_at >= start,
                b.starts_at < start + timedelta(days=1),
            )
            .order_by(b.starts_at)
        )
        rows = await self._session.execute(query)
        return [ScheduleRow(*r) for r in rows]


class SqlCatalog:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def service(self, service_id: int) -> Service:
        r = await self._session.get(
            ServiceRow, service_id
        )
        if r is None:
            raise LookupError(f"service {service_id}")
        return Service(
            r.id, r.name, r.kind, r.duration_minutes,
            r.price,
        )

    async def customer(
        self, customer_id: int
    ) -> Customer:
        r = await self._session.get(
            CustomerRow, customer_id
        )
        if r is None:
            raise LookupError(f"customer {customer_id}")
        return Customer(
            r.id, r.email, r.is_member, r.corporate_id
        )

    async def location(
        self, location_id: int
    ) -> Location:
        r = await self._session.get(
            LocationRow, location_id
        )
        if r is None:
            raise LookupError(f"location {location_id}")
        return Location(
            r.id, r.name, r.region, r.currency
        )


class SqlCustomerDirectory:
    """For reactions that run after the request's
    transaction: each lookup gets its own session."""

    def __init__(
        self, sessions: async_sessionmaker[AsyncSession]
    ) -> None:
        self._sessions = sessions

    async def customer(
        self, customer_id: int
    ) -> Customer:
        async with self._sessions() as session:
            return await SqlCatalog(session).customer(
                customer_id
            )
