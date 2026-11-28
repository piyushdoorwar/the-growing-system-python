from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from cadence.domain import AddOn, Booking, Money, TimeSlot
from cadence.domain.events import BookingConfirmed
from cadence.domain.lifecycle import InvalidTransition

TEN = datetime(2027, 3, 6, 10, tzinfo=UTC)


def test_money_refuses_to_go_negative() -> None:
    with pytest.raises(ValueError):
        Money(Decimal("-50"), "USD")


def test_money_refuses_floats() -> None:
    with pytest.raises(TypeError):
        Money(19.99, "USD")  # type: ignore[arg-type]


def test_dollars_and_rupees_do_not_mix() -> None:
    with pytest.raises(ValueError):
        Money(Decimal("10"), "USD") + Money(Decimal("10"), "INR")


def test_currency_is_normalised() -> None:
    assert Money(Decimal("1"), "inr") == Money(Decimal("1"), "INR")


def test_a_slot_cannot_run_backwards() -> None:
    with pytest.raises(ValueError):
        TimeSlot(TEN, TEN - timedelta(minutes=1))


def test_naive_times_are_refused() -> None:
    with pytest.raises(ValueError):
        TimeSlot(datetime(2027, 3, 6, 10), datetime(2027, 3, 6, 11))


def booking() -> Booking:
    b = Booking(customer_id=1, provider_id=2, location_id=1, service_id=3,
                slot=TimeSlot(TEN, TEN + timedelta(minutes=45)),
                price=Money(Decimal("40"), "USD"))
    b.saved_as(99)
    return b


def test_confirm_records_an_event() -> None:
    b = booking()
    b.confirm("ch_1")
    events = b.pull_events()
    assert events == [BookingConfirmed(99, 1, 2, TEN)]
    assert b.pull_events() == []  # pulled once


def test_cannot_skip_the_lifecycle() -> None:
    b = booking()
    with pytest.raises(InvalidTransition):
        b.complete()


def test_add_on_must_fit_the_shift() -> None:
    b = booking()
    treatment = AddOn("Treatment", 20, Money(Decimal("15"), "USD"))
    b.add_add_on(treatment, shift_end=TEN + timedelta(hours=2))
    assert b.slot.end == TEN + timedelta(minutes=65)
    assert b.price == Money(Decimal("55"), "USD")
    with pytest.raises(ValueError):
        b.add_add_on(treatment, shift_end=TEN + timedelta(minutes=70))


def test_status_has_no_setter() -> None:
    b = booking()
    with pytest.raises(AttributeError):
        b.status = "completed"  # type: ignore[misc, assignment]
