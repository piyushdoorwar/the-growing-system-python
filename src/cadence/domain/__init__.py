"""Plain data the booking flow passes around."""

from dataclasses import dataclass, replace
from datetime import date, datetime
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
class Booking:
    customer_id: int
    provider_id: int
    location_id: int
    service_id: int
    start: datetime
    end: datetime
    price: Decimal
    charge_id: str

    def copy_for_date(self, day: date) -> "Booking":
        """Prototype: same booking, another day."""
        start = datetime.combine(
            day, self.start.timetz()
        )
        return replace(
            self,
            start=start,
            end=start + (self.end - self.start),
            charge_id="",
        )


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
