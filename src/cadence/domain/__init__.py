"""Plain data the booking flow passes around."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Service:
    id: int
    name: str
    kind: str  # "haircut", "massage", "dental", ...
    duration_minutes: int
    price: Decimal


@dataclass(frozen=True, slots=True)
class Customer:
    id: int
    email: str
    is_member: bool = False
    corporate_id: int | None = None


@dataclass(frozen=True, slots=True)
class Location:
    id: int
    name: str
    region: str  # "US", "IN", "GB"
    currency: str  # "usd", "inr", "gbp"


@dataclass(frozen=True, slots=True)
class PaymentResult:
    success: bool
    charge_id: str = ""
    error: str = ""

    @classmethod
    def ok(cls, charge_id: str) -> "PaymentResult":
        return cls(True, charge_id)

    @classmethod
    def declined(cls, why: str = "") -> "PaymentResult":
        return cls(False, error=why or "declined")


@dataclass(frozen=True, slots=True)
class RefundResult:
    success: bool
    refund_id: str = ""
    error: str = ""


# Re-exported so callers can write
# `from cadence.domain import Booking`.
from cadence.domain.booking import AddOn, Booking  # noqa: E402
from cadence.domain.values import Money, TimeSlot  # noqa: E402

__all__ = [
    "AddOn",
    "Booking",
    "Customer",
    "Location",
    "Money",
    "PaymentResult",
    "RefundResult",
    "Service",
    "TimeSlot",
]
