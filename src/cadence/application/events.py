"""An in-process event bus for domain events."""

import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable

log = logging.getLogger("cadence.events")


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
