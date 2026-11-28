"""HTTP endpoints for bookings. Thin on purpose."""

import os

import httpx2
import psycopg
from fastapi import APIRouter, HTTPException

from cadence.infra.email import EmailNotifier
from cadence.infra.postgres import (
    PostgresBookingRepository,
    PostgresCatalog,
)
from cadence.infra.stripe import StripeGateway
from cadence.services.booking import (
    BookingRequest,
    BookingService,
)
from cadence.services.pricing import WeekendPricing

router = APIRouter(prefix="/api/bookings")


@router.post("")
async def create_booking(
    req: BookingRequest,
) -> dict[str, object]:
    # Temporary wiring. Chapter 5 gives it a real home.
    env = os.environ
    async with (
        await psycopg.AsyncConnection.connect(
            env["DATABASE_URL"]
        ) as conn,
        httpx2.AsyncClient() as http,
    ):
        catalog = PostgresCatalog(conn)
        bookings = BookingService(
            PostgresBookingRepository(conn),
            WeekendPricing(),
            StripeGateway(http, env["STRIPE_KEY"]),
            EmailNotifier(env["SMTP_HOST"]),
        )
        result = await bookings.create_booking(
            req,
            await catalog.service(req.service_id),
            await catalog.customer(req.customer_id),
        )
    if not result.success:
        raise HTTPException(409, result.error)
    return {
        "id": result.booking_id,
        "price": result.price,
    }
