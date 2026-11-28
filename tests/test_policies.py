from decimal import Decimal

from cadence.application.policies import policy_for


def test_massage_needs_a_twenty_minute_buffer() -> None:
    massage = policy_for("massage")
    assert massage.buffer_minutes_after == 20


def test_dental_takes_a_quarter_up_front() -> None:
    dental = policy_for("dental")
    assert dental.deposit_fraction == Decimal("0.25")


def test_unknown_kinds_get_the_default() -> None:
    assert policy_for("yoga").buffer_minutes_after == 0
