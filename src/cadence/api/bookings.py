"""HTTP endpoints for bookings. Thin on purpose."""

import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from cadence.services.booking import (
    BookingRequest,
    BookingService,
)

router = APIRouter(prefix="/api/bookings")


def get_booking_service() -> BookingService:
    return BookingService(os.environ)


Bookings = Annotated[
    BookingService, Depends(get_booking_service)
]


@router.post("")
async def create_booking(
    req: BookingRequest, bookings: Bookings
) -> dict[str, object]:
    result = await bookings.create_booking(req)
    if not result.success:
        raise HTTPException(400, result.error)
    return {
        "id": result.booking_id,
        "price": result.price,
    }
