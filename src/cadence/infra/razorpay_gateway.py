"""Razorpay, for bookings in India."""

import asyncio
from decimal import Decimal

import razorpay
from razorpay.errors import (
    BadRequestError,
    GatewayError,
)

from cadence.domain import PaymentResult


class RazorpayGateway:
    """card_token is a Razorpay payment id from
    Checkout; charging means capturing it."""

    def __init__(self, client: razorpay.Client) -> None:
        self._client = client

    async def charge(
        self, amount: Decimal, currency: str,
        card_token: str, idempotency_key: str = "",
    ) -> PaymentResult:
        if amount <= 0:
            return PaymentResult.declined("bad amount")
        paise = int(amount * 100)
        try:
            # The SDK is synchronous: run it in a
            # thread so the event loop keeps serving.
            payment = await asyncio.to_thread(
                self._client.payment.capture,
                card_token,
                paise,
                {"currency": currency.upper()},
            )
        except (BadRequestError, GatewayError) as e:
            # Keep the promise: a decline is a result.
            return PaymentResult.declined(str(e))
        return PaymentResult.ok(payment["id"])
