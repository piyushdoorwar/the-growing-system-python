"""HTTP endpoints for bookings. Thin on purpose."""

from fastapi import APIRouter, HTTPException

from cadence.api.schemas import BookingIn, BookingOut
from cadence.application.booking import BookingResult
from cadence.application.commands import (
    CreateBooking,
    Invalid,
    RevenueByLocation,
    RevenueRow,
)
from cadence.deps import Mediator

router = APIRouter(prefix="/api")


@router.post("/bookings", status_code=201)
async def create_booking(
    body: BookingIn, mediator: Mediator
) -> BookingOut:
    req = body.to_request()
    try:
        result: BookingResult = await mediator.send(
            CreateBooking(req)
        )
    except Invalid as e:
        raise HTTPException(422, str(e)) from None
    if not result.success:
        raise HTTPException(409, result.error)
    assert result.booking_id and result.price
    return BookingOut(
        id=result.booking_id,
        price=result.price,
        start=req.start,
    )


@router.get("/reports/revenue/{year}/{month}")
async def revenue(
    year: int, month: int, mediator: Mediator
) -> list[RevenueRow]:
    rows: list[RevenueRow] = await mediator.send(
        RevenueByLocation(year, month)
    )
    return rows
