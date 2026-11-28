"""mypy fails this file if an adapter drifts from
the protocol it is supposed to satisfy."""

import httpx2
import razorpay

from cadence.infra.razorpay_gateway import (
    RazorpayGateway,
)
from cadence.infra.stripe import StripeGateway
from cadence.services.ports import (
    PaymentGateway,
    RefundGateway,
)


def test_adapters_fit_their_seams() -> None:
    http = httpx2.AsyncClient()
    stripe = StripeGateway(http, "sk_test")
    client = razorpay.Client(auth=("k", "s"))
    rzp = RazorpayGateway(client)
    gateways: list[PaymentGateway] = [stripe, rzp]
    refunds: RefundGateway = stripe
    assert gateways and refunds
