"""The transactional outbox: events are saved with
the change that caused them, and sent later."""

import dataclasses
import json
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
)

from cadence.application.events import EventBus
from cadence.domain.events import EVENT_TYPES
from cadence.infra.db import OutboxRow

log = logging.getLogger("cadence.outbox")


def _encode(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(type(value))


class SqlOutbox:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, event: object) -> None:
        assert dataclasses.is_dataclass(event)
        self._session.add(
            OutboxRow(
                topic=type(event).__name__,
                payload=json.dumps(
                    dataclasses.asdict(event),  # type: ignore[arg-type]
                    default=_encode,
                ),
                created_at=datetime.now(UTC),
            )
        )  # committed by the caller, with the booking


def decode(row: OutboxRow) -> object:
    cls = EVENT_TYPES[row.topic]
    data = json.loads(row.payload)
    for f in dataclasses.fields(cls):
        if f.type in (datetime, "datetime"):
            data[f.name] = datetime.fromisoformat(
                data[f.name]
            )
    return cls(**data)


async def relay_once(
    sessions: async_sessionmaker[AsyncSession],
    bus: EventBus,
    batch: int = 100,
) -> int:
    """Send what's waiting. Run it in a loop, in a
    worker process. Returns how many were sent."""
    async with sessions() as session, session.begin():
        rows = (
            await session.scalars(
                select(OutboxRow)
                .where(OutboxRow.sent_at.is_(None))
                .order_by(OutboxRow.id)
                .limit(batch)
                # Two relays never take the same rows.
                .with_for_update(skip_locked=True)
            )
        ).all()
        for row in rows:
            row.attempts += 1
            await bus.publish(decode(row))
            row.sent_at = datetime.now(UTC)
    return len(rows)
