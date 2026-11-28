"""The outbox relay: python -m cadence.worker"""

import asyncio
import logging

from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)

from cadence.infra.outbox import relay_once
from cadence.infra.repositories import (
    SqlCustomerDirectory,
)
from cadence.main import build_events
from cadence.settings import Settings

log = logging.getLogger("cadence.worker")


async def main() -> None:
    settings = Settings()
    engine = create_async_engine(settings.database_url)
    sessions = async_sessionmaker(
        engine, expire_on_commit=False
    )
    bus = build_events(
        settings, SqlCustomerDirectory(sessions)
    )
    try:
        while True:
            sent = await relay_once(sessions, bus)
            if sent == 0:
                await asyncio.sleep(1)  # nothing to do
    finally:
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
