"""A booking's lifecycle: which moves are legal."""

from enum import StrEnum


class BookingStatus(StrEnum):
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    CHECKED_IN = "checked_in"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


S = BookingStatus

# Every legal move, in one place.
type Moves = dict[S, frozenset[S]]

ALLOWED: Moves = {
    S.REQUESTED: frozenset({S.CONFIRMED, S.CANCELLED}),
    S.CONFIRMED: frozenset(
        {S.CHECKED_IN, S.CANCELLED, S.NO_SHOW}
    ),
    S.CHECKED_IN: frozenset({S.COMPLETED}),
    S.COMPLETED: frozenset(),
    S.CANCELLED: frozenset(),
    S.NO_SHOW: frozenset(),
}


class InvalidTransition(Exception):
    pass


def move(
    current: BookingStatus, target: BookingStatus
) -> BookingStatus:
    if target not in ALLOWED[current]:
        raise InvalidTransition(
            f"can't go from {current} to {target}"
        )
    return target
