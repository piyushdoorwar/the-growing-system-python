"""Domain events and an in-process event bus."""

import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime

log = logging.getLogger("cadence.events")


@dataclass(frozen=True, slots=True)
class BookingConfirmed:
    booking_id: int
    customer_id: int
    customer_email: str
    provider_id: int
    start: datetime


type Handler = Callable[[object], Awaitable[None]]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]]
        self._handlers = defaultdict(list)

    def subscribe(
        self, event_type: type, handler: Handler
    ) -> None:
        self._handlers[event_type].append(handler)

    async def publish(self, event: object) -> None:
        for handler in self._handlers[type(event)]:
            try:
                await handler(event)
            except Exception:
                # One broken listener must not undo
                # a booking the customer paid for.
                log.exception(
                    "handler %s failed for %r",
                    getattr(handler, "__name__", handler),
                    event,
                )
