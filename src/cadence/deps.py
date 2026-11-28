"""The composition root: who builds what, and
how long it lives."""

from collections.abc import AsyncIterator
from typing import Annotated

import httpx2
from fastapi import Depends, Request
from psycopg import AsyncConnection

from cadence.infra.email import EmailNotifier
from cadence.infra.postgres import (
    PostgresBookingRepository,
    PostgresCatalog,
)
from cadence.infra.stripe import StripeGateway
from cadence.services.booking import BookingService
from cadence.services.pricing import WeekendPricing
from cadence.settings import Settings

# ---- app lifetime: built once, in lifespan ----


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_http(request: Request) -> httpx2.AsyncClient:
    http: httpx2.AsyncClient = request.app.state.http
    return http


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


def get_booking_service(
    conn: Conn, http: Http, settings: SettingsDep
) -> BookingService:
    key = settings.stripe_key.get_secret_value()
    return BookingService(
        PostgresBookingRepository(conn),
        WeekendPricing(),
        StripeGateway(http, key),
        EmailNotifier(settings.smtp_host),
    )


Catalog = Annotated[PostgresCatalog, Depends(get_catalog)]
Bookings = Annotated[
    BookingService, Depends(get_booking_service)
]
