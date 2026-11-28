"""Stripe, behind the PaymentGateway seam."""

from decimal import Decimal

import httpx2

from cadence.domain import PaymentResult, RefundResult


class StripeGateway:
    def __init__(
        self, http: httpx2.AsyncClient, api_key: str
    ) -> None:
        self._http = http
        self._key = api_key

    async def charge(
        self, amount: Decimal, currency: str,
        card_token: str, idempotency_key: str = "",
    ) -> PaymentResult:
        if amount <= 0:
            return PaymentResult.declined("bad amount")
        headers = {"Authorization": f"Bearer {self._key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        resp = await self._http.post(
            "https://api.stripe.com/v1/charges",
            headers=headers,
            data={
                "amount": str(int(amount * 100)),
                "currency": currency,
                "source": card_token,
            },
        )
        if resp.status_code != 200:
            return PaymentResult.declined()
        return PaymentResult.ok(resp.json()["id"])

    async def refund(
        self, charge_id: str,
        amount: Decimal | None = None,
    ) -> RefundResult:
        data = {"charge": charge_id}
        if amount is not None:
            data["amount"] = str(int(amount * 100))
        resp = await self._http.post(
            "https://api.stripe.com/v1/refunds",
            headers={
                "Authorization": f"Bearer {self._key}"
            },
            data=data,
        )
        if resp.status_code != 200:
            return RefundResult(False, error="refused")
        return RefundResult(True, resp.json()["id"])
