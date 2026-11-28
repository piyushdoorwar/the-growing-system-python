"""Storage, with psycopg's async connection."""

from datetime import datetime

import psycopg

from cadence.domain import (
    Booking,
    Customer,
    Location,
    Service,
)


class PostgresBookingRepository:
    def __init__(
        self, conn: psycopg.AsyncConnection
    ) -> None:
        self._conn = conn

    async def add(self, booking: Booking) -> int:
        cur = await self._conn.execute(
            """INSERT INTO bookings
                 (customer_id, provider_id, service_id,
                  starts_at, ends_at, price, status,
                  charge_id)
               VALUES (%s, %s, %s, %s, %s, %s,
                       'confirmed', %s)
               RETURNING id""",
            (booking.customer_id, booking.provider_id,
             booking.service_id, booking.start,
             booking.end, booking.price,
             booking.charge_id),
        )
        row = await cur.fetchone()
        await self._conn.commit()
        assert row is not None
        return int(row[0])

    async def has_overlap(
        self, provider_id: int, start: datetime,
        end: datetime,
    ) -> bool:
        cur = await self._conn.execute(
            """SELECT 1 FROM bookings
               WHERE provider_id = %s
                 AND status <> 'cancelled'
                 AND %s < ends_at AND %s > starts_at
               LIMIT 1""",
            (provider_id, start, end),
        )
        return await cur.fetchone() is not None


class PostgresCatalog:
    def __init__(
        self, conn: psycopg.AsyncConnection
    ) -> None:
        self._conn = conn

    async def service(self, service_id: int) -> Service:
        cur = await self._conn.execute(
            "SELECT id, name, kind, duration_minutes,"
            " price FROM services WHERE id = %s",
            (service_id,),
        )
        row = await cur.fetchone()
        if row is None:
            raise LookupError(f"service {service_id}")
        return Service(*row)

    async def customer(
        self, customer_id: int
    ) -> Customer:
        cur = await self._conn.execute(
            "SELECT id, email, is_member"
            " FROM customers WHERE id = %s",
            (customer_id,),
        )
        row = await cur.fetchone()
        if row is None:
            raise LookupError(f"customer {customer_id}")
        return Customer(*row)

    async def location(
        self, location_id: int
    ) -> Location:
        cur = await self._conn.execute(
            "SELECT id, name, region, currency"
            " FROM locations WHERE id = %s",
            (location_id,),
        )
        row = await cur.fetchone()
        if row is None:
            raise LookupError(f"location {location_id}")
        return Location(*row)
