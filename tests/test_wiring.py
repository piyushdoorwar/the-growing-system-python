"""Lifetimes: request-scoped things must not leak
between requests, and must be shared within one."""

from itertools import count
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from cadence import deps
from cadence.application.clock import SystemClock
from cadence.application.events import EventBus
from cadence.application.pricing import RulePricing
from cadence.application.regions import GatewayFactory
from cadence.deps import Bookings, Catalog
from cadence.settings import Settings

_ids = count(1)


class FakeSession:
    def __init__(self) -> None:
        self.n = next(_ids)


async def fake_session() -> Any:
    yield FakeSession()


def make_app() -> FastAPI:
    app = FastAPI()

    @app.get("/probe")
    async def probe(
        bookings: Bookings, catalog: Catalog
    ) -> dict[str, int]:
        repo = bookings._repo
        return {
            "service": repo._session.n,  # type: ignore[attr-defined]
            "catalog": catalog._session.n,  # type: ignore[attr-defined]
        }

    app.dependency_overrides[deps.get_session] = fake_session
    app.dependency_overrides[deps.get_gateways] = (
        lambda: GatewayFactory({})
    )
    app.dependency_overrides[deps.get_clock] = SystemClock
    app.dependency_overrides[deps.get_pricing] = (
        lambda: RulePricing([])
    )
    app.dependency_overrides[deps.get_events] = EventBus
    app.dependency_overrides[deps.get_settings] = (
        lambda: Settings(
            database_url="postgresql://test",
            stripe_key="sk_test",  # type: ignore[arg-type]
        )
    )
    return app


def test_one_session_per_request() -> None:
    client = TestClient(make_app())
    first = client.get("/probe").json()
    second = client.get("/probe").json()
    # shared inside a request...
    assert first["service"] == first["catalog"]
    # ...never across requests
    assert first["service"] != second["service"]


def test_missing_settings_fail_at_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(
        "CADENCE_STRIPE_KEY", raising=False
    )
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]
