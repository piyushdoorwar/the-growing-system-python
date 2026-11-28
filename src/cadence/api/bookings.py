"""HTTP endpoints for bookings. Thin on purpose."""

from fastapi import APIRouter, HTTPException

from cadence.api.schemas import BookingIn, BookingOut
from cadence.deps import Bookings, Catalog

router = APIRouter(prefix="/api/bookings")


@router.post("", status_code=201)
async def create_booking(
    body: BookingIn,
    bookings: Bookings,
    catalog: Catalog,
) -> BookingOut:
    req = body.to_request()
    result = await bookings.create_booking(
        req,
        await catalog.service(req.service_id),
        await catalog.customer(req.customer_id),
        await catalog.location(req.location_id),
    )
    if not result.success:
        raise HTTPException(409, result.error)
    assert result.booking_id and result.price
    return BookingOut(
        id=result.booking_id,
        price=result.price,
        start=req.start,
    )
