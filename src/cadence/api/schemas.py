"""The HTTP contract. Separate from the domain, so
either can change without breaking the other."""

from datetime import datetime
from decimal import Decimal

from pydantic import AwareDatetime, BaseModel, Field

from cadence.application.booking import BookingRequest


class BookingIn(BaseModel):
    customer_id: int = Field(gt=0)
    location_id: int = Field(gt=0)
    provider_id: int = Field(gt=0)
    service_id: int = Field(gt=0)
    start: AwareDatetime  # no naive times allowed
    card_token: str = Field(min_length=1)

    def to_request(self) -> BookingRequest:
        return BookingRequest(
            customer_id=self.customer_id,
            location_id=self.location_id,
            provider_id=self.provider_id,
            service_id=self.service_id,
            start=self.start,
            card_token=self.card_token,
        )


class BookingOut(BaseModel):
    id: int
    price: Decimal
    start: datetime
