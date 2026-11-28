"""BookingService: the booking policy, nothing else."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from cadence.application.clock import Clock
from cadence.application.policies import policy_for
from cadence.application.ports import (
    BookingRepository,
    Outbox,
    PricingCalculator,
    SlotTaken,
    UnitOfWork,
)
from cadence.application.regions import GatewayFactory
from cadence.domain import (
    Booking,
    Customer,
    Location,
    Money,
    Service,
    TimeSlot,
)


@dataclass(frozen=True, slots=True)
class BookingRequest:
    customer_id: int
    location_id: int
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
        uow: UnitOfWork,
        repo: BookingRepository,
        pricing: PricingCalculator,
        gateways: GatewayFactory,
        outbox: Outbox,
        clock: Clock,
    ) -> None:
        self._uow = uow
        self._repo = repo
        self._pricing = pricing
        self._gateways = gateways
        self._outbox = outbox
        self._clock = clock

    async def create_booking(
        self,
        req: BookingRequest,
        service: Service,
        customer: Customer,
        location: Location,
    ) -> BookingResult:
        if req.start < self._clock.now():
            return BookingResult.fail("In the past.")
        policy = policy_for(service.kind)
        slot = TimeSlot(
            req.start,
            req.start + timedelta(
                minutes=service.duration_minutes
                + policy.buffer_minutes_after
            ),
        )
        if await self._repo.has_overlap(
            req.provider_id, slot.start, slot.end
        ):
            return BookingResult.fail("Slot taken.")

        price = Money(
            self._pricing.price_for(
                service, req.start, customer
            ),
            location.currency,
        )
        booking = Booking(
            customer_id=customer.id,
            provider_id=req.provider_id,
            location_id=location.id,
            service_id=service.id,
            slot=slot,
            price=price,
        )
        # 1. Reserve: hold the slot in a short
        # transaction of its own. If another request
        # won the race, the database says so here,
        # before anyone's card is charged.
        try:
            await self._repo.add(booking)
            await self._uow.commit()
        except SlotTaken:
            await self._uow.rollback()
            return BookingResult.fail(
                "That slot was just taken."
            )

        # 2. Pay.
        to_charge = price.times(policy.deposit_fraction)
        gateway = self._gateways.for_region(
            location.region
        )
        payment = await gateway.charge(
            to_charge.amount, location.currency,
            req.card_token,
            idempotency_key=f"booking-{booking.id}",
        )

        # 3. Confirm, or let the slot go.
        if not payment.success:
            booking.release()
            await self._repo.save(booking)
            await self._uow.commit()
            return BookingResult.fail("Card declined.")
        booking.confirm(payment.charge_id)
        await self._repo.save(booking)
        # Saved in the same transaction as the
        # booking: both happen, or neither does.
        for event in booking.pull_events():
            await self._outbox.add(event)
        await self._uow.commit()
        assert booking.id is not None
        return BookingResult.ok(booking.id, price.amount)
