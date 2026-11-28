"""Customer messages, assembled step by step."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Self

type Span = tuple[datetime, datetime]


@dataclass(frozen=True, slots=True)
class Message:
    subject: str
    body: str
    language: str = "en"
    calendar_invite: Span | None = None
    links: tuple[str, ...] = field(default=())


class MessageBuilder:
    """For messages whose parts depend on each
    other. Simple ones use Message(...) directly."""

    def __init__(self) -> None:
        self._subject = ""
        self._body = ""
        self._language = "en"
        self._invite: Span | None = None
        self._links: list[str] = []

    def with_subject(self, subject: str) -> Self:
        self._subject = subject
        return self

    def with_body(self, body: str) -> Self:
        self._body = body
        return self

    def in_language(self, language: str) -> Self:
        self._language = language
        return self

    def with_calendar_invite(
        self, start: datetime, end: datetime
    ) -> Self:
        if end <= start:
            raise ValueError("invite ends too early")
        self._invite = (start, end)
        self._links.append("/bookings/calendar.ics")
        return self

    def build(self) -> Message:
        if not self._subject:
            raise ValueError("a message needs a subject")
        return Message(
            self._subject,
            self._body,
            self._language,
            self._invite,
            tuple(self._links),
        )
