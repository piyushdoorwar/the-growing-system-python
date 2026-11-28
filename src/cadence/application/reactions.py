"""Things that happen because a booking happened."""

from cadence.application.events import BookingConfirmed
from cadence.application.ports import Notifier
from cadence.domain import Customer


class SendConfirmation:
    def __init__(self, notifier: Notifier) -> None:
        self._notifier = notifier

    async def __call__(self, event: object) -> None:
        assert isinstance(event, BookingConfirmed)
        who = Customer(
            event.customer_id, event.customer_email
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
