"""Every gateway keeps the same promise on declines."""

from decimal import Decimal

import razorpay
from razorpay.errors import BadRequestError

from cadence.infra.razorpay_gateway import (
    RazorpayGateway,
)


class DecliningPayments:
    def capture(self, *args: object) -> dict[str, str]:
        raise BadRequestError("card declined")


async def test_razorpay_decline_is_a_result() -> None:
    client = razorpay.Client(auth=("key", "secret"))
    client.payment = DecliningPayments()
    gateway = RazorpayGateway(client)
    result = await gateway.charge(
        Decimal("500"), "inr", "pay_123"
    )
    assert not result.success
    assert "declined" in result.error


async def test_zero_amount_is_a_result() -> None:
    client = razorpay.Client(auth=("key", "secret"))
    result = await RazorpayGateway(client).charge(
        Decimal("0"), "inr", "pay_123"
    )
    assert not result.success
