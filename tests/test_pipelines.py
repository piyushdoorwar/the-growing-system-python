from datetime import UTC, datetime

import pytest

from cadence.application.booking import BookingRequest
from cadence.application.clock import SystemClock
from cadence.application.notifications import (
    Confirmation,
    SentLog,
)
from cadence.application.validation import (
    Check,
    NotBanned,
    SlotInFuture,
    run_checks,
)
from cadence.domain import Customer
from cadence.domain.lifecycle import (
    BookingStatus as S,
)
from cadence.domain.lifecycle import (
    InvalidTransition,
    move,
)


def request(start: datetime, customer: int = 1) -> BookingRequest:
    return BookingRequest(
        customer_id=customer, location_id=1, provider_id=1,
        service_id=1, start=start, card_token="tok",
    )


async def test_chain_stops_at_first_failure() -> None:
    past = datetime(2020, 1, 1, tzinfo=UTC)
    checks: list[Check] = [SlotInFuture(SystemClock()), NotBanned({1})]
    error = await run_checks(checks, request(past))
    assert error == "Start is in the past."


async def test_chain_passes_a_good_request() -> None:
    later = datetime(2099, 1, 1, tzinfo=UTC)
    checks: list[Check] = [SlotInFuture(SystemClock()), NotBanned({9})]
    assert await run_checks(checks, request(later)) is None


def test_you_cannot_check_in_a_cancelled_booking() -> None:
    with pytest.raises(InvalidTransition):
        move(S.CANCELLED, S.CHECKED_IN)
    assert move(S.CONFIRMED, S.CHECKED_IN) is S.CHECKED_IN


class Outbox:
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, customer: Customer, subject: str, body: str) -> None:
        self.sent.append(subject)


async def test_template_sends_then_records() -> None:
    out, log = Outbox(), SentLog()
    await Confirmation(out, log).send(Customer(5, "c@x.test"), 99)
    assert out.sent == ["Your booking is confirmed"]
    assert log.entries == [(5, 99, "Confirmation")]
