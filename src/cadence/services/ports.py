"""The seams BookingService talks through."""

from datetime import datetime
from decimal import Decimal
from typing import Protocol

from cadence.domain import (
    Booking,
    Customer,
    PaymentResult,
    Service,
)


class BookingRepository(Protocol):
    """Talks to storage. Answers to the database team."""

    async def add(self, booking: Booking) -> int: ...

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
        card_token: str,
    ) -> PaymentResult: ...


class Notifier(Protocol):
    """Tells the customer. Answers to marketing."""

    async def send(
        self, customer: Customer, subject: str,
        body: str,
    ) -> None: ...
