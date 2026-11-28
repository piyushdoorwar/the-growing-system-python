"""The test Priya couldn't write in Chapter 2."""

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import create_autospec

from cadence.application.booking import (
    BookingRequest,
    BookingService,
)
from cadence.application.events import EventBus
from cadence.application.ports import PaymentGateway
from cadence.application.pricing import RulePricing
from cadence.application.regions import GatewayFactory
from cadence.domain import Customer, Location, Service
from cadence.domain.events import BookingConfirmed
from cadence.domain.lifecycle import BookingStatus
from tests.fakes import (
    FakeBookingRepository,
    FakeGateway,
    FakeUnitOfWork,
    FixedClock,
)

CUT = Service(1, "Cut", "haircut", 45, Decimal("40"))
DENTAL = Service(2, "Check-up", "dental", 30, Decimal("120"))
ASHA = Customer(1, "asha@example.com")
PUNE = Location(1, "Pune", "IN", "inr")
MONDAY_10 = datetime(2027, 3, 8, 10, tzinfo=UTC)


def make(repo: FakeBookingRepository, gateway: FakeGateway, events: EventBus | None = None):  # type: ignore[no-untyped-def]
    uow = FakeUnitOfWork()
    service = BookingService(
        uow, repo, RulePricing([]),
        GatewayFactory({"IN": lambda: gateway}),
        events or EventBus(), FixedClock(),
    )
    return service, uow


def request(service: Service = CUT) -> BookingRequest:
    return BookingRequest(ASHA.id, PUNE.id, 7, service.id, MONDAY_10, "tok")


async def test_taken_slot_is_rejected_and_card_is_not_charged() -> None:
    repo, gateway = FakeBookingRepository(overlap=True), FakeGateway()
    service, _ = make(repo, gateway)

    result = await service.create_booking(request(), CUT, ASHA, PUNE)

    assert not result.success
    assert gateway.charges == []  # the whole point: no charge


async def test_a_good_booking_is_confirmed_and_announced() -> None:
    repo, gateway, events = FakeBookingRepository(), FakeGateway(), EventBus()
    heard: list[object] = []

    async def listen(event: object) -> None:
        heard.append(event)

    events.subscribe(BookingConfirmed, listen)
    service, uow = make(repo, gateway, events)

    result = await service.create_booking(request(), CUT, ASHA, PUNE)

    assert result.success and result.price == Decimal("40")
    assert repo.saved[1].status is BookingStatus.CONFIRMED
    assert uow.commits == 2  # reserve, then confirm
    assert heard == [BookingConfirmed(1, ASHA.id, 7, MONDAY_10)]


async def test_dental_takes_a_quarter_up_front_in_rupees() -> None:
    gateway = FakeGateway()
    service, _ = make(FakeBookingRepository(), gateway)
    await service.create_booking(request(DENTAL), DENTAL, ASHA, PUNE)
    assert gateway.charges == [(Decimal("30.00"), "inr")]


async def test_a_declined_card_frees_the_slot_quietly() -> None:
    repo, events = FakeBookingRepository(), EventBus()
    heard: list[object] = []

    async def listen(event: object) -> None:
        heard.append(event)

    events.subscribe(BookingConfirmed, listen)
    service, _ = make(repo, FakeGateway(approve=False), events)

    result = await service.create_booking(request(), CUT, ASHA, PUNE)

    assert result.error == "Card declined."
    assert repo.saved[1].status is BookingStatus.CANCELLED
    assert heard == []


async def test_with_a_library_mock_for_a_one_off() -> None:
    # create_autospec builds a mock with the real
    # signature, so a misspelled method fails loudly.
    gateway = create_autospec(PaymentGateway, instance=True)
    service = BookingService(
        FakeUnitOfWork(), FakeBookingRepository(overlap=True),
        RulePricing([]), GatewayFactory({"IN": lambda: gateway}),
        EventBus(), FixedClock(),
    )
    await service.create_booking(request(), CUT, ASHA, PUNE)
    gateway.charge.assert_not_called()
