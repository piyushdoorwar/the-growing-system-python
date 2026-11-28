"""Value objects: defined by their value, valid
from the moment they exist."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            raise TypeError("Money needs a Decimal.")
        if self.amount < 0:
            raise ValueError("Money cannot be negative.")
        if len(self.currency) != 3:
            raise ValueError("Use a 3-letter currency.")
        # frozen, so set the normalised value this way
        object.__setattr__(
            self, "currency", self.currency.upper()
        )

    def __add__(self, other: "Money") -> "Money":
        if other.currency != self.currency:
            raise ValueError(
                f"Can't add {other.currency}"
                f" to {self.currency}."
            )
        return Money(
            self.amount + other.amount, self.currency
        )

    def times(self, factor: Decimal) -> "Money":
        return Money(
            (self.amount * factor).quantize(
                Decimal("0.01")
            ),
            self.currency,
        )


@dataclass(frozen=True, slots=True)
class TimeSlot:
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if self.start.tzinfo is None:
            raise ValueError("Use aware datetimes.")
        if self.end <= self.start:
            raise ValueError("End must be after start.")

    def overlaps(self, other: "TimeSlot") -> bool:
        return (
            self.start < other.end
            and self.end > other.start
        )

    def extended_by(self, minutes: int) -> "TimeSlot":
        return TimeSlot(
            self.start,
            self.end + timedelta(minutes=minutes),
        )
