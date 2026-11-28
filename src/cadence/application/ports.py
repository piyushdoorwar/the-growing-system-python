"""The seams BookingService talks through."""

from datetime import datetime
from decimal import Decimal
from typing import Protocol

from cadence.domain import (
    Booking,
    Customer,
    PaymentResult,
    RefundResult,
    Service,
)


class UnitOfWork(Protocol):
    """Commits everything staged, or nothing.
    An AsyncSession already is one."""

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class SlotTaken(Exception):
    """Another booking holds this slot."""


class BookingRepository(Protocol):
    """Talks to storage. Answers to the database team."""

    async def add(self, booking: Booking) -> None:
        """Stage a new booking and give it an id.
        Raises SlotTaken if the database refuses."""
        ...

    async def save(self, booking: Booking) -> None: ...

    async def get(self, booking_id: int) -> Booking: ...

    async def has_overlap(
        self, provider_id: int, start: datetime,
        end: datetime,
    ) -> bool: ...


class PricingCalculator(Protocol):
    """Knows what a booking costs. Answers to finance."""

    def price_for(
        self, service: Service, start: datetime,
        customer: Customer,
    ) -> Decimal: ...


class PaymentGateway(Protocol):
    """Takes money. Answers to finance."""

    async def charge(
        self, amount: Decimal, currency: str,
        card_token: str, idempotency_key: str = "",
    ) -> PaymentResult:
        """Charge a card. The same idempotency_key
        never charges twice, so retries are safe.

        The promise every gateway keeps:
        - Returns a PaymentResult. A decline is a
          result, never an exception.
        - success is True only if money moved.
        - On success, charge_id can be refunded.
        - Bad input (zero, negative) is a failed
          result, not an exception.
        """
        ...


class Outbox(Protocol):
    """Messages to send, saved in the same
    transaction as the change that caused them."""

    async def add(self, event: object) -> None: ...


class RefundGateway(Protocol):
    """Gives money back. For the admin screen."""

    async def refund(
        self, charge_id: str,
        amount: Decimal | None = None,
    ) -> RefundResult: ...


class Notifier(Protocol):
    """Tells the customer. Answers to marketing."""

    async def send(
        self, customer: Customer, subject: str,
        body: str,
    ) -> None: ...
