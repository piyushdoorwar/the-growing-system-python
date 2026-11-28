"""What a booking costs: a list of pricing rules."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cadence.domain import Customer, Service


@dataclass(frozen=True, slots=True)
class Quote:
    service: Service
    start: datetime
    customer: Customer


# A strategy with one method and no state is a
# function. This is the whole "interface".
type PriceRule = Callable[[Decimal, Quote], Decimal]


def weekend_surcharge(
    price: Decimal, q: Quote
) -> Decimal:
    if q.start.weekday() >= 5:
        return price * Decimal("1.20")
    return price


def member_discount(
    price: Decimal, q: Quote
) -> Decimal:
    if q.customer.is_member:
        return price * Decimal("0.85")
    return price


def off_peak(
    price: Decimal, q: Quote
) -> Decimal:
    weekday_morning = (
        q.start.weekday() < 5 and q.start.hour < 11
    )
    if weekday_morning:
        return price * Decimal("0.90")
    return price


@dataclass(frozen=True, slots=True)
class CorporateRates:
    """A strategy with data: still callable."""

    # (company id, service id) -> agreed price
    rates: Mapping[tuple[int, int], Decimal]

    def __call__(
        self, price: Decimal, q: Quote
    ) -> Decimal:
        company = q.customer.corporate_id
        if company is None:
            return price
        return self.rates.get(
            (company, q.service.id), price
        )


class RulePricing:
    def __init__(
        self, rules: Sequence[PriceRule]
    ) -> None:
        self._rules = tuple(rules)

    def price_for(
        self, service: Service, start: datetime,
        customer: Customer,
    ) -> Decimal:
        quote = Quote(service, start, customer)
        price = service.price
        # Order matters, and this is the one place
        # that decides it.
        for rule in self._rules:
            price = rule(price, quote)
        return price.quantize(Decimal("0.01"))
