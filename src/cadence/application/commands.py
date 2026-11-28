"""Commands (writes), queries (reads), and the
behaviours that wrap them."""

import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from cadence.application.booking import (
    BookingRequest,
    BookingResult,
    BookingService,
)
from cadence.application.dispatch import Handler
from cadence.application.validation import (
    Check,
    run_checks,
)
from cadence.domain import Customer, Location, Service

log = logging.getLogger("cadence.dispatch")


# ---- write side ----


@dataclass(frozen=True, slots=True)
class CreateBooking:
    request: BookingRequest


class Catalog(Protocol):
    async def service(
        self, service_id: int
    ) -> Service: ...

    async def customer(
        self, customer_id: int
    ) -> Customer: ...

    async def location(
        self, location_id: int
    ) -> Location: ...


class CreateBookingHandler:
    def __init__(
        self, catalog: Catalog, bookings: BookingService
    ) -> None:
        self._catalog = catalog
        self._bookings = bookings

    async def __call__(
        self, cmd: CreateBooking
    ) -> BookingResult:
        req = cmd.request
        return await self._bookings.create_booking(
            req,
            await self._catalog.service(req.service_id),
            await self._catalog.customer(req.customer_id),
            await self._catalog.location(req.location_id),
        )


# ---- read side: the message only; the handler
# lives in infra, next to the SQL it runs ----


@dataclass(frozen=True, slots=True)
class RevenueByLocation:
    year: int
    month: int


@dataclass(frozen=True, slots=True)
class RevenueRow:
    location: str
    service: str
    total: str  # a Decimal, as text, ready for JSON
    count: int


# ---- behaviours: wrapped around every message ----


class Invalid(Exception):
    pass


def validation(checks: Sequence[Check]) -> Any:
    async def behaviour(
        message: object, next_: Handler
    ) -> Any:
        if isinstance(message, CreateBooking):
            error = await run_checks(
                checks, message.request
            )
            if error is not None:
                raise Invalid(error)
        return await next_(message)

    return behaviour


async def timing(message: object, next_: Handler) -> Any:
    started = time.perf_counter()
    try:
        return await next_(message)
    finally:
        ms = (time.perf_counter() - started) * 1000
        log.info(
            "%s took %.1f ms", type(message).__name__, ms
        )
