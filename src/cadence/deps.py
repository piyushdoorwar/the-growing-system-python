"""The composition root: who builds what, and
how long it lives."""

from collections.abc import AsyncIterator
from typing import Annotated

import httpx2
from fastapi import Depends, Request
from psycopg import AsyncConnection

from cadence.infra.postgres import (
    PostgresBookingRepository,
    PostgresCatalog,
)
from cadence.infra.razorpay_gateway import (
    RazorpayGateway,
)
from cadence.infra.stripe import StripeGateway
from cadence.infra.wrappers import LoggingPaymentGateway
from cadence.services.booking import BookingService
from cadence.services.clock import Clock
from cadence.services.events import EventBus
from cadence.services.ports import PricingCalculator
from cadence.services.regions import GatewayFactory
from cadence.settings import Settings

# ---- app lifetime: built once, in lifespan ----


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_http(request: Request) -> httpx2.AsyncClient:
    http: httpx2.AsyncClient = request.app.state.http
    return http


def get_pricing(request: Request) -> PricingCalculator:
    pricing: PricingCalculator = request.app.state.pricing
    return pricing


def get_events(request: Request) -> EventBus:
    events: EventBus = request.app.state.events
    return events


def get_clock(request: Request) -> Clock:
    clock: Clock = request.app.state.clock
    return clock


def get_gateways(request: Request) -> GatewayFactory:
    http = request.app.state.http
    settings = request.app.state.settings
    stripe = LoggingPaymentGateway(
        StripeGateway(
            http, settings.stripe_key.get_secret_value()
        )
    )
    india = LoggingPaymentGateway(
        RazorpayGateway(request.app.state.razorpay)
    )
    return GatewayFactory(
        {
            "US": lambda: stripe,
            "GB": lambda: stripe,
            "IN": lambda: india,
        }
    )


# ---- request lifetime: one per request ----


async def get_conn(
    request: Request,
) -> AsyncIterator[AsyncConnection]:
    async with request.app.state.pool.connection() as c:
        yield c


SettingsDep = Annotated[Settings, Depends(get_settings)]
Http = Annotated[httpx2.AsyncClient, Depends(get_http)]
Conn = Annotated[AsyncConnection, Depends(get_conn)]


def get_catalog(conn: Conn) -> PostgresCatalog:
    return PostgresCatalog(conn)


Gateways = Annotated[
    GatewayFactory, Depends(get_gateways)
]
ClockDep = Annotated[Clock, Depends(get_clock)]
Events = Annotated[EventBus, Depends(get_events)]
Pricing = Annotated[
    PricingCalculator, Depends(get_pricing)
]


def get_booking_service(
    conn: Conn,
    gateways: Gateways,
    clock: ClockDep,
    pricing: Pricing,
    events: Events,
) -> BookingService:
    return BookingService(
        PostgresBookingRepository(conn),
        pricing,
        gateways,
        events,
        clock,
    )


Catalog = Annotated[PostgresCatalog, Depends(get_catalog)]
Bookings = Annotated[
    BookingService, Depends(get_booking_service)
]
