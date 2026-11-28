"""BookingService: the booking policy, nothing else."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from cadence.application.clock import Clock
from cadence.application.events import (
    BookingConfirmed,
    EventBus,
)
from cadence.application.policies import policy_for
from cadence.application.ports import (
    BookingRepository,
    PricingCalculator,
    UnitOfWork,
)
from cadence.application.regions import GatewayFactory
from cadence.domain import (
    Booking,
    Customer,
    Location,
    Service,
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
        events: EventBus,
        clock: Clock,
    ) -> None:
        self._uow = uow
        self._repo = repo
        self._pricing = pricing
        self._gateways = gateways
        self._events = events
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
        gateway = self._gateways.for_region(
            location.region
        )
        payment = await gateway.charge(
            to_charge, location.currency, req.card_token
        )
        if not payment.success:
            return BookingResult.fail("Card declined.")

        booking = Booking(
            req.customer_id, req.provider_id,
            location.id, service.id, req.start, end,
            price, payment.charge_id,
        )
        booking_id = await self._repo.add(booking)
        await self._uow.commit()  # one transaction

        # Announce it. Who listens is not our business.
        await self._events.publish(
            BookingConfirmed(
                booking_id, customer.id, customer.email,
                req.provider_id, req.start,
            )
        )
        return BookingResult.ok(booking_id, price)
