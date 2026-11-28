"""Cadence: builds the FastAPI app."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
import razorpay
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)

from cadence.api import bookings, health
from cadence.application.clock import SystemClock
from cadence.application.events import EventBus
from cadence.application.pricing import (
    RulePricing,
    member_discount,
    off_peak,
    weekend_surcharge,
)
from cadence.application.reactions import (
    AwardLoyaltyPoints,
    CustomerDirectory,
    SendConfirmation,
)
from cadence.domain.events import BookingConfirmed
from cadence.infra.email import EmailNotifier
from cadence.infra.repositories import (
    SqlCustomerDirectory,
)
from cadence.infra.resilience import CircuitBreaker
from cadence.infra.wrappers import CachingPricing
from cadence.settings import Settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()  # fails fast if invalid
    engine = create_async_engine(
        settings.database_url, pool_size=10
    )
    async with httpx2.AsyncClient(timeout=10) as http:
        app.state.settings = settings
        app.state.http = http
        sessions = async_sessionmaker(
            engine, expire_on_commit=False
        )
        app.state.sessions = sessions
        app.state.clock = SystemClock()
        # app lifetime: the breaker must remember
        # failures across requests
        app.state.stripe_breaker = CircuitBreaker()
        # app lifetime, so the cache outlives requests
        app.state.pricing = CachingPricing(
            RulePricing(
                [
                    weekend_surcharge,
                    off_peak,
                    member_discount,
                ]
            )
        )
        app.state.events = build_events(
            settings, SqlCustomerDirectory(sessions)
        )
        app.state.razorpay = razorpay.Client(
            auth=(
                settings.razorpay_key_id,
                settings.razorpay_secret.get_secret_value(),
            )
        )
        yield


def build_events(
    settings: Settings, customers: CustomerDirectory
) -> EventBus:
    events = EventBus()
    email = EmailNotifier(settings.smtp_host)
    events.subscribe(
        BookingConfirmed,
        SendConfirmation(email, customers),
    )
    events.subscribe(
        BookingConfirmed, AwardLoyaltyPoints()
    )
    return events


def create_app() -> FastAPI:
    app = FastAPI(title="Cadence", lifespan=lifespan)
    app.include_router(bookings.router)
    app.include_router(health.router)
    return app


app = create_app()
