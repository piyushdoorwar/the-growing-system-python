"""Two customers, one slot, the same instant.
Needs PostgreSQL: set CADENCE_TEST_DATABASE_URL."""

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)

from cadence.application.booking import (
    BookingRequest,
    BookingService,
)
from cadence.application.clock import SystemClock
from cadence.application.pricing import RulePricing
from cadence.application.regions import GatewayFactory
from cadence.domain import (
    Customer,
    Location,
    PaymentResult,
    Service,
)
from cadence.infra.outbox import SqlOutbox
from cadence.infra.repositories import (
    SqlBookingRepository,
)

URL = os.environ.get("CADENCE_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    URL is None, reason="needs PostgreSQL"
)

CUT = Service(1, "Cut", "haircut", 45, Decimal("40"))
NYC = Location(1, "SoHo", "US", "usd")
SLOT = datetime(2099, 3, 6, 10, tzinfo=UTC)


@pytest.fixture(scope="module")
def migrated() -> Iterator[None]:
    assert URL is not None
    os.environ["CADENCE_DATABASE_URL"] = URL
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture
async def engine(migrated: None) -> AsyncIterator[AsyncEngine]:
    assert URL is not None
    engine = create_async_engine(URL)
    async with engine.begin() as conn:
        await conn.execute(text(
            "TRUNCATE outbox, bookings, customers, services, locations"
        ))
        for sql in [
            "INSERT INTO locations VALUES (1, 'SoHo', 'US', 'usd')",
            "INSERT INTO services VALUES (1, 'Cut', 'haircut', 45, 40)",
            "INSERT INTO customers VALUES"
            " (1, 'Ann', 'ann@example.com', false, null),"
            " (2, 'Bo', 'bo@example.com', false, null)",
        ]:
            await conn.execute(text(sql))
    yield engine
    await engine.dispose()


class CountingGateway:
    def __init__(self) -> None:
        self.charges = 0

    async def charge(self, amount, currency, token, idempotency_key=""):  # type: ignore[no-untyped-def]
        self.charges += 1
        await asyncio.sleep(0.05)  # Stripe takes a moment
        return PaymentResult.ok(f"ch_{self.charges}")


async def never(*args: object) -> bool:
    return False


@pytest.mark.parametrize("blind", [False, True])
async def test_two_customers_one_slot(engine: AsyncEngine, blind: bool) -> None:
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    gateway = CountingGateway()
    factory = GatewayFactory({"US": lambda: gateway})

    async def book(customer_id: int) -> str | None:
        async with sessions() as session:
            repo = SqlBookingRepository(session)
            if blind:
                # Simulate the race window: the friendly
                # check sees nothing, so only the
                # database can stop the second booking.
                repo.has_overlap = never  # type: ignore[method-assign, assignment]
            service = BookingService(
                session, repo,
                RulePricing([]), factory, SqlOutbox(session),
                SystemClock(),
            )
            req = BookingRequest(customer_id, 1, 7, 1, SLOT, "tok")
            who = Customer(customer_id, f"{customer_id}@example.com")
            result = await service.create_booking(req, CUT, who, NYC)
            return None if result.success else result.error

    outcomes = await asyncio.gather(book(1), book(2))
    assert outcomes.count(None) == 1  # one winner
    assert gateway.charges == 1  # nobody paid for a slot they lost
    if blind:
        assert "That slot was just taken." in outcomes
    async with engine.connect() as conn:
        live = await conn.scalar(text(
            "SELECT count(*) FROM bookings WHERE status <> 'cancelled'"
        ))
    assert live == 1
