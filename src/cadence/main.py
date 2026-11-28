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

from cadence.api import bookings
from cadence.application.clock import SystemClock
from cadence.application.events import (
    BookingConfirmed,
    EventBus,
)
from cadence.application.pricing import (
    RulePricing,
    member_discount,
    off_peak,
    weekend_surcharge,
)
from cadence.application.reactions import (
    AwardLoyaltyPoints,
    SendConfirmation,
)
from cadence.infra.email import EmailNotifier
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
        app.state.sessions = async_sessionmaker(
            engine, expire_on_commit=False
        )
        app.state.clock = SystemClock()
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
        app.state.events = build_events(settings)
        app.state.razorpay = razorpay.Client(
            auth=(
                settings.razorpay_key_id,
                settings.razorpay_secret.get_secret_value(),
            )
        )
        yield


def build_events(settings: Settings) -> EventBus:
    events = EventBus()
    email = EmailNotifier(settings.smtp_host)
    events.subscribe(
        BookingConfirmed, SendConfirmation(email)
    )
    events.subscribe(
        BookingConfirmed, AwardLoyaltyPoints()
    )
    return events


def create_app() -> FastAPI:
    app = FastAPI(title="Cadence", lifespan=lifespan)
    app.include_router(bookings.router)
    return app


app = create_app()
