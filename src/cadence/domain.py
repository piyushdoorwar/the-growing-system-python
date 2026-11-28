"""Plain data the booking flow passes around."""

from dataclasses import dataclass
from datetime import datetime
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


@dataclass(frozen=True, slots=True)
class Booking:
    customer_id: int
    provider_id: int
    service_id: int
    start: datetime
    end: datetime
    price: Decimal
    charge_id: str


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
