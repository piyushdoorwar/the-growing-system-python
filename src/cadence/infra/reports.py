"""Read-side handlers: straight to SQL, shaped for
the screen, no domain objects."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cadence.application.commands import (
    RevenueByLocation,
    RevenueRow,
)
from cadence.infra.db import (
    BookingRow,
    LocationRow,
    ServiceRow,
)


class RevenueByLocationHandler:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def __call__(
        self, q: RevenueByLocation
    ) -> list[RevenueRow]:
        b, s, loc = BookingRow, ServiceRow, LocationRow
        start = datetime(q.year, q.month, 1, tzinfo=UTC)
        end = datetime(
            q.year + q.month // 12, q.month % 12 + 1, 1,
            tzinfo=UTC,
        )
        query = (
            select(
                loc.name, s.name,
                func.sum(b.price), func.count(b.id),
            )
            .join(s, s.id == b.service_id)
            .join(loc, loc.id == b.location_id)
            .where(
                b.status == "completed",
                b.starts_at >= start,
                b.starts_at < end,
            )
            .group_by(loc.name, s.name)
            .order_by(loc.name, s.name)
        )
        rows = await self._session.execute(query)
        return [
            RevenueRow(l_name, s_name, str(total), n)
            for l_name, s_name, total, n in rows
        ]
