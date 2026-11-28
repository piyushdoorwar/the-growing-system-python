"""The Booking entity: identity, behaviour, and
state it protects."""

from dataclasses import dataclass
from datetime import date, datetime

from cadence.domain.events import (
    BookingCancelled,
    BookingConfirmed,
)
from cadence.domain.lifecycle import BookingStatus as S
from cadence.domain.lifecycle import move
from cadence.domain.values import Money, TimeSlot


@dataclass(frozen=True, slots=True)
class AddOn:
    name: str
    duration_minutes: int
    price: Money


class Booking:
    """An aggregate root: every change goes
    through a method that checks the rules."""

    __slots__ = (
        "_id", "customer_id", "provider_id",
        "location_id", "service_id", "_slot",
        "_price", "_status", "_charge_id",
        "_add_ons", "_events",
    )

    def __init__(
        self,
        *,
        customer_id: int,
        provider_id: int,
        location_id: int,
        service_id: int,
        slot: TimeSlot,
        price: Money,
        status: S = S.REQUESTED,
        charge_id: str = "",
        id: int | None = None,
    ) -> None:
        self._id = id
        self.customer_id = customer_id
        self.provider_id = provider_id
        self.location_id = location_id
        self.service_id = service_id
        self._slot = slot  # already valid
        self._price = price  # already valid
        self._status = status
        self._charge_id = charge_id
        self._add_ons: list[AddOn] = []
        self._events: list[object] = []

    # ---- read-only views of protected state ----

    @property
    def id(self) -> int | None:
        return self._id

    @property
    def slot(self) -> TimeSlot:
        return self._slot

    @property
    def price(self) -> Money:
        return self._price

    @property
    def status(self) -> S:
        return self._status

    @property
    def charge_id(self) -> str:
        return self._charge_id

    @property
    def add_ons(self) -> tuple[AddOn, ...]:
        return tuple(self._add_ons)

    # ---- behaviour: the only way to change it ----

    def saved_as(self, booking_id: int) -> None:
        if self._id is not None:
            raise ValueError("Booking already has an id.")
        self._id = booking_id

    def confirm(self, charge_id: str) -> None:
        if not charge_id:
            raise ValueError("Confirming needs a charge.")
        self._status = move(self._status, S.CONFIRMED)
        self._charge_id = charge_id
        self._record(
            BookingConfirmed(
                self._require_id(), self.customer_id,
                self.provider_id, self._slot.start,
            )
        )

    def release(self) -> None:
        """A hold that never became a booking (the
        card was declined). Frees the slot; nothing
        to tell the customer about."""
        self._status = move(self._status, S.CANCELLED)

    def check_in(self) -> None:
        self._status = move(self._status, S.CHECKED_IN)

    def complete(self) -> None:
        self._status = move(self._status, S.COMPLETED)

    def cancel(self) -> None:
        self._status = move(self._status, S.CANCELLED)
        self._record(
            BookingCancelled(
                self._require_id(), self.customer_id
            )
        )

    def add_add_on(
        self, add_on: AddOn, shift_end: datetime
    ) -> None:
        """Rule across the aggregate: add-ons must
        not run past the provider's shift."""
        longer = self._slot.extended_by(
            add_on.duration_minutes
        )
        if longer.end > shift_end:
            raise ValueError(
                "Add-on would run past the shift."
            )
        self._add_ons.append(add_on)
        self._slot = longer
        self._price = self._price + add_on.price

    def copy_for_date(self, day: date) -> "Booking":
        """Prototype: a new, unsaved request for
        another day, same time and length."""
        length = self._slot.end - self._slot.start
        start = datetime.combine(
            day, self._slot.start.timetz()
        )
        return Booking(
            customer_id=self.customer_id,
            provider_id=self.provider_id,
            location_id=self.location_id,
            service_id=self.service_id,
            slot=TimeSlot(start, start + length),
            price=self._price,
        )

    def pull_events(self) -> list[object]:
        events, self._events = self._events, []
        return events

    def _record(self, event: object) -> None:
        self._events.append(event)

    def _require_id(self) -> int:
        if self._id is None:
            raise ValueError("Save the booking first.")
        return self._id
