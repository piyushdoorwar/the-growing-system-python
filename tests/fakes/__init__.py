"""Hand-written test doubles for Cadence's seams."""

from datetime import UTC, datetime
from decimal import Decimal

from cadence.domain import Booking, PaymentResult


class FakeBookingRepository:
    """A fake: a working, in-memory repository."""

    def __init__(self, overlap: bool = False) -> None:
        self.overlap = overlap
        self.saved: dict[int, Booking] = {}

    async def add(self, booking: Booking) -> None:
        booking.saved_as(len(self.saved) + 1)
        self.saved[booking.id] = booking  # type: ignore[index]

    async def save(self, booking: Booking) -> None:
        self.saved[booking.id] = booking  # type: ignore[index]

    async def get(self, booking_id: int) -> Booking:
        return self.saved[booking_id]

    async def has_overlap(self, *args: object) -> bool:
        return self.overlap


class FakeUnitOfWork:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class FakeGateway:
    """A stub (canned answers) that is also a mock
    (it records the calls, so tests can assert)."""

    def __init__(self, approve: bool = True) -> None:
        self.approve = approve
        self.charges: list[tuple[Decimal, str]] = []
        self.keys: list[str] = []

    async def charge(
        self, amount: Decimal, currency: str, card_token: str,
        idempotency_key: str = "",
    ) -> PaymentResult:
        self.charges.append((amount, currency))
        self.keys.append(idempotency_key)
        if self.approve:
            return PaymentResult.ok(f"ch_{len(self.charges)}")
        return PaymentResult.declined()


class FixedClock:
    def __init__(self, now: datetime | None = None) -> None:
        self._now = now or datetime(2027, 3, 1, 9, tzinfo=UTC)

    def now(self) -> datetime:
        return self._now


class FakeOutbox:
    def __init__(self) -> None:
        self.events: list[object] = []

    async def add(self, event: object) -> None:
        self.events.append(event)
