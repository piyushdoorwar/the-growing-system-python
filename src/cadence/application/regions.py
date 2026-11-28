"""Choosing per-region implementations."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from cadence.application.ports import (
    Notifier,
    PaymentGateway,
)


class UnsupportedRegion(LookupError):
    pass


# ---- Factory: one product, chosen by region ----


class GatewayFactory:
    def __init__(
        self,
        makers: Mapping[
            str, Callable[[], PaymentGateway]
        ],
    ) -> None:
        self._makers = makers

    def for_region(self, region: str) -> PaymentGateway:
        try:
            make = self._makers[region]
        except KeyError:
            raise UnsupportedRegion(region) from None
        return make()


# ---- Abstract Factory: a family that must match ----


class TaxCalculator(Protocol):
    def tax_on(self, amount: Decimal) -> Decimal: ...


@dataclass(frozen=True, slots=True)
class FlatTax:
    rate: Decimal

    def tax_on(self, amount: Decimal) -> Decimal:
        return (amount * self.rate).quantize(
            Decimal("0.01")
        )


@dataclass(frozen=True, slots=True)
class RegionServices:
    gateway: PaymentGateway
    sms: Notifier
    tax: TaxCalculator
    currency: str
