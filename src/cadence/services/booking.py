"""BookingService: the booking policy, nothing else."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from pydantic import BaseModel

from cadence.domain import Booking, Customer, Service
from cadence.services.policies import policy_for
from cadence.services.ports import (
    BookingRepository,
    Notifier,
    PaymentGateway,
    PricingCalculator,
)


class BookingRequest(BaseModel):
    customer_id: int
    provider_id: int
    service_id: int
    start: datetime
    card_token: str


@dataclass(frozen=True, slots=True)
class BookingResult:
    success: bool
    booking_id: int | None = None
    price: Decimal | None = None
    error: str | None = None

    @classmethod
    def ok(
        cls, booking_id: int, price: Decimal
    ) -> "BookingResult":
        return cls(True, booking_id, price)

    @classmethod
    def fail(cls, error: str) -> "BookingResult":
        return cls(False, error=error)


class BookingService:
    def __init__(
        self,
        repo: BookingRepository,
        pricing: PricingCalculator,
        payments: PaymentGateway,
        notifier: Notifier,
    ) -> None:
        self._repo = repo
        self._pricing = pricing
        self._payments = payments
        self._notifier = notifier

    async def create_booking(
        self,
        req: BookingRequest,
        service: Service,
        customer: Customer,
    ) -> BookingResult:
        policy = policy_for(service.kind)
        end = req.start + timedelta(
            minutes=service.duration_minutes
            + policy.buffer_minutes_after
        )
        if await self._repo.has_overlap(
            req.provider_id, req.start, end
        ):
            return BookingResult.fail("Slot taken.")

        price = self._pricing.price_for(
            service, req.start, customer
        )
        to_charge = price * policy.deposit_fraction
        payment = await self._payments.charge(
            to_charge, "usd", req.card_token
        )
        if not payment.success:
            return BookingResult.fail("Card declined.")

        booking = Booking(
            req.customer_id, req.provider_id,
            service.id, req.start, end, price,
            payment.charge_id,
        )
        booking_id = await self._repo.add(booking)

        await self._notifier.send(
            customer,
            "Your booking is confirmed",
            f"See you at {req.start:%a %d %b, %H:%M}.",
        )
        return BookingResult.ok(booking_id, price)
