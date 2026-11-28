"""A small mediator: one handler per message type,
with behaviours wrapped around every send."""

from collections.abc import Awaitable, Callable, Sequence
from typing import Any

type Handler = Callable[[Any], Awaitable[Any]]
type Behaviour = Callable[[Any, Handler], Awaitable[Any]]


class NoHandler(LookupError):
    pass


class Dispatcher:
    def __init__(
        self, behaviours: Sequence[Behaviour] = ()
    ) -> None:
        self._handlers: dict[type, Handler] = {}
        self._behaviours = tuple(behaviours)

    def register(
        self, message_type: type, handler: Handler
    ) -> None:
        self._handlers[message_type] = handler

    async def send(self, message: object) -> Any:
        try:
            handler = self._handlers[type(message)]
        except KeyError:
            raise NoHandler(type(message)) from None
        # Wrap the handler in every behaviour, the
        # first one outermost.
        call = handler
        for behaviour in reversed(self._behaviours):
            call = _wrap(behaviour, call)
        return await call(message)


def _wrap(
    behaviour: Behaviour, inner: Handler
) -> Handler:
    async def wrapped(message: object) -> Any:
        return await behaviour(message, inner)

    return wrapped
