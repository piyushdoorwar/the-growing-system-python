"""Things that happen because a booking happened."""

from typing import Protocol

from cadence.application.ports import Notifier
from cadence.domain import Customer
from cadence.domain.events import BookingConfirmed


class CustomerDirectory(Protocol):
    async def customer(
        self, customer_id: int
    ) -> Customer: ...


class SendConfirmation:
    def __init__(
        self, notifier: Notifier,
        customers: CustomerDirectory,
    ) -> None:
        self._notifier = notifier
        self._customers = customers

    async def __call__(self, event: object) -> None:
        assert isinstance(event, BookingConfirmed)
        who = await self._customers.customer(
            event.customer_id
        )
        await self._notifier.send(
            who,
            "Your booking is confirmed",
            f"See you at {event.start:%a %d %b, %H:%M}.",
        )


class AwardLoyaltyPoints:
    def __init__(self) -> None:
        self.points: dict[int, int] = {}

    async def __call__(self, event: object) -> None:
        assert isinstance(event, BookingConfirmed)
        cid = event.customer_id
        self.points[cid] = self.points.get(cid, 0) + 10
