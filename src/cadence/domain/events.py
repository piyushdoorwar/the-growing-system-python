"""Domain events: business facts, in business words."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class BookingConfirmed:
    booking_id: int
    customer_id: int
    provider_id: int
    start: datetime


@dataclass(frozen=True, slots=True)
class BookingCancelled:
    booking_id: int
    customer_id: int


# For turning stored messages back into events.
EVENT_TYPES: dict[str, type] = {
    t.__name__: t
    for t in (BookingConfirmed, BookingCancelled)
}
