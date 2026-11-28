"""The composition root: who builds what, and
how long it lives."""

from collections.abc import AsyncIterator
from typing import Annotated

import httpx2
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from cadence.application.booking import BookingService
from cadence.application.clock import Clock
from cadence.application.commands import (
    CreateBooking,
    CreateBookingHandler,
    RevenueByLocation,
    timing,
    validation,
)
from cadence.application.dispatch import Dispatcher
from cadence.application.events import EventBus
from cadence.application.ports import PricingCalculator
from cadence.application.regions import GatewayFactory
from cadence.application.validation import (
    Check,
    SlotInFuture,
)
from cadence.infra.outbox import SqlOutbox
from cadence.infra.razorpay_gateway import (
    RazorpayGateway,
)
from cadence.infra.reports import RevenueByLocationHandler
from cadence.infra.repositories import (
    SqlBookingRepository,
    SqlCatalog,
)
from cadence.infra.resilience import (
    GuardedGateway,
    RetryingGateway,
)
from cadence.infra.stripe import StripeGateway
from cadence.infra.wrappers import LoggingPaymentGateway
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
        GuardedGateway(
            RetryingGateway(
                StripeGateway(
                    http,
                    settings.stripe_key.get_secret_value(),
                )
            ),
            request.app.state.stripe_breaker,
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


async def get_session(
    request: Request,
) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessions() as session:
        yield session  # closed (and rolled back if
        # never committed) when the request ends


SettingsDep = Annotated[Settings, Depends(get_settings)]
Http = Annotated[httpx2.AsyncClient, Depends(get_http)]
Session = Annotated[
    AsyncSession, Depends(get_session)
]


def get_catalog(session: Session) -> SqlCatalog:
    return SqlCatalog(session)


Gateways = Annotated[
    GatewayFactory, Depends(get_gateways)
]
ClockDep = Annotated[Clock, Depends(get_clock)]
Events = Annotated[EventBus, Depends(get_events)]
Pricing = Annotated[
    PricingCalculator, Depends(get_pricing)
]


def get_booking_service(
    session: Session,
    gateways: Gateways,
    clock: ClockDep,
    pricing: Pricing,
) -> BookingService:
    return BookingService(
        session,
        SqlBookingRepository(session),
        pricing,
        gateways,
        SqlOutbox(session),
        clock,
    )


Catalog = Annotated[SqlCatalog, Depends(get_catalog)]

Bookings = Annotated[
    BookingService, Depends(get_booking_service)
]


def get_dispatcher(
    session: Session,
    bookings: Bookings,
    catalog: Catalog,
    clock: ClockDep,
) -> Dispatcher:
    """Built per request: its handlers hold the
    request's session."""
    checks: list[Check] = [SlotInFuture(clock)]
    dispatcher = Dispatcher(
        behaviours=[timing, validation(checks)]
    )
    dispatcher.register(
        CreateBooking,
        CreateBookingHandler(catalog, bookings),
    )
    dispatcher.register(
        RevenueByLocation,
        RevenueByLocationHandler(session),
    )
    return dispatcher


Mediator = Annotated[
    Dispatcher, Depends(get_dispatcher)
]
