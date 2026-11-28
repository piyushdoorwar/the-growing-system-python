"""Per-service-type booking rules, as data."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class ServicePolicy:
    buffer_minutes_after: int = 0
    # 1 = full amount up front, 0.25 = a deposit
    deposit_fraction: Decimal = Decimal(1)


POLICIES = {
    "haircut": ServicePolicy(),
    "massage": ServicePolicy(buffer_minutes_after=20),
    "dental": ServicePolicy(
        deposit_fraction=Decimal("0.25")
    ),
}


def policy_for(kind: str) -> ServicePolicy:
    return POLICIES.get(kind, ServicePolicy())
