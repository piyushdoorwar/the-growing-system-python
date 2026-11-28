"""Booking checks, run as a chain."""

from collections.abc import Awaitable, Callable, Sequence

from cadence.application.booking import BookingRequest
from cadence.application.clock import Clock

# A check returns None if happy, or an error that
# stops the chain.
type Check = Callable[
    [BookingRequest], Awaitable[str | None]
]


class SlotInFuture:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    async def __call__(
        self, req: BookingRequest
    ) -> str | None:
        if req.start < self._clock.now():
            return "Start is in the past."
        return None


class NotBanned:
    def __init__(self, banned: set[int]) -> None:
        self._banned = banned

    async def __call__(
        self, req: BookingRequest
    ) -> str | None:
        if req.customer_id in self._banned:
            return "Customer is banned."
        return None


async def run_checks(
    checks: Sequence[Check], req: BookingRequest
) -> str | None:
    for check in checks:
        if (error := await check(req)) is not None:
            return error  # stop at the first failure
    return None
