"""Notifications share one skeleton: Template
Method, with an abstract base class."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from cadence.application.ports import Notifier
from cadence.domain import Customer


@dataclass(frozen=True, slots=True)
class Text:
    subject: str
    body: str


class SentLog:
    def __init__(self) -> None:
        self.entries: list[tuple[int, int, str]] = []

    async def record(
        self, customer_id: int, booking_id: int,
        kind: str,
    ) -> None:
        self.entries.append(
            (customer_id, booking_id, kind)
        )


class Notification(ABC):
    def __init__(
        self, notifier: Notifier, sent: SentLog
    ) -> None:
        self._notifier = notifier
        self._sent = sent

    async def send(
        self, customer: Customer, booking_id: int
    ) -> None:
        """The fixed skeleton. Subclasses fill in
        build() and nothing else."""
        text = self.build(customer, booking_id)
        await self._notifier.send(
            customer, text.subject, text.body
        )
        await self._sent.record(
            customer.id, booking_id,
            type(self).__name__,
        )

    @abstractmethod
    def build(
        self, customer: Customer, booking_id: int
    ) -> Text: ...


class Confirmation(Notification):
    def build(
        self, customer: Customer, booking_id: int
    ) -> Text:
        return Text(
            "Your booking is confirmed",
            f"Booking {booking_id}: see you soon!",
        )


class Reminder(Notification):
    def build(
        self, customer: Customer, booking_id: int
    ) -> Text:
        return Text(
            "See you tomorrow",
            f"A reminder about booking {booking_id}.",
        )
