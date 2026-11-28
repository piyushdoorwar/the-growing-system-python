"""End to end: a real HTTP request through the real
app, wiring and database, with a fake gateway."""

from collections.abc import AsyncIterator
from decimal import Decimal

import httpx2
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cadence import deps
from cadence.application.events import EventBus
from cadence.application.pricing import RulePricing
from cadence.application.regions import GatewayFactory
from cadence.infra.db import (
    BookingRow,
    CustomerRow,
    LocationRow,
    ServiceRow,
)
from cadence.main import create_app
from tests.fakes import FakeGateway, FixedClock


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[tuple[httpx2.AsyncClient, FakeGateway]]:
    session.add_all([
        LocationRow(id=1, name="SoHo", region="US", currency="usd"),
        ServiceRow(id=1, name="Cut", kind="haircut", duration_minutes=45, price=Decimal("40")),
        CustomerRow(id=1, name="Ann", email="ann@example.com"),
    ])
    await session.commit()
    gateway = FakeGateway()
    app = create_app()

    async def same_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[deps.get_session] = same_session
    app.dependency_overrides[deps.get_gateways] = lambda: GatewayFactory({"US": lambda: gateway})
    app.dependency_overrides[deps.get_clock] = FixedClock
    app.dependency_overrides[deps.get_pricing] = lambda: RulePricing([])
    app.dependency_overrides[deps.get_events] = EventBus
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://cadence") as http:
        yield http, gateway


BODY = {
    "customer_id": 1, "location_id": 1, "provider_id": 7, "service_id": 1,
    "start": "2027-03-08T10:00:00+00:00", "card_token": "tok_visa",
}


async def test_a_customer_can_book(client, session: AsyncSession) -> None:  # type: ignore[no-untyped-def]
    http, gateway = client
    resp = await http.post("/api/bookings", json=BODY)
    assert resp.status_code == 201, resp.text
    assert resp.json()["price"] == "40.00"
    row = await session.scalar(select(BookingRow))
    assert row is not None and row.status == "confirmed"
    assert len(gateway.charges) == 1


async def test_the_same_slot_twice_is_a_conflict(client) -> None:  # type: ignore[no-untyped-def]
    http, gateway = client
    assert (await http.post("/api/bookings", json=BODY)).status_code == 201
    second = await http.post("/api/bookings", json={**BODY, "customer_id": 1})
    assert second.status_code == 409
    assert len(gateway.charges) == 1


async def test_naive_times_are_refused_at_the_door(client) -> None:  # type: ignore[no-untyped-def]
    http, _ = client
    resp = await http.post("/api/bookings", json={**BODY, "start": "2027-03-08T10:00:00"})
    assert resp.status_code == 422


async def test_ready_checks_the_database(client) -> None:  # type: ignore[no-untyped-def]
    http, _ = client
    assert (await http.get("/health/live")).json() == {"status": "ok"}
    assert (await http.get("/health/ready")).status_code == 200
