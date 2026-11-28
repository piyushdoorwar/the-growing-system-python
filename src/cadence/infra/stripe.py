"""Stripe, behind the PaymentGateway seam."""

from decimal import Decimal

import httpx2

from cadence.domain import PaymentResult


class StripeGateway:
    def __init__(
        self, http: httpx2.AsyncClient, api_key: str
    ) -> None:
        self._http = http
        self._key = api_key

    async def charge(
        self, amount: Decimal, currency: str,
        card_token: str,
    ) -> PaymentResult:
        resp = await self._http.post(
            "https://api.stripe.com/v1/charges",
            headers={
                "Authorization": f"Bearer {self._key}"
            },
            data={
                "amount": str(int(amount * 100)),
                "currency": currency,
                "source": card_token,
            },
        )
        if resp.status_code != 200:
            return PaymentResult(False, error="declined")
        return PaymentResult(True, resp.json()["id"])
