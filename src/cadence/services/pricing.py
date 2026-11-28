"""What a booking costs."""

from datetime import datetime
from decimal import Decimal

from cadence.domain import Customer, Service

WEEKEND_UPLIFT = Decimal("1.20")


class WeekendPricing:
    def price_for(
        self, service: Service, start: datetime,
        customer: Customer,
    ) -> Decimal:
        if start.weekday() >= 5:
            return service.price * WEEKEND_UPLIFT
        return service.price
