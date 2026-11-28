"""HTTP endpoints for bookings. Thin on purpose."""

from fastapi import APIRouter, HTTPException

from cadence.deps import Bookings, Catalog
from cadence.services.booking import BookingRequest

router = APIRouter(prefix="/api/bookings")


@router.post("")
async def create_booking(
    req: BookingRequest,
    bookings: Bookings,
    catalog: Catalog,
) -> dict[str, object]:
    result = await bookings.create_booking(
        req,
        await catalog.service(req.service_id),
        await catalog.customer(req.customer_id),
        await catalog.location(req.location_id),
    )
    if not result.success:
        raise HTTPException(409, result.error)
    return {
        "id": result.booking_id,
        "price": result.price,
    }
