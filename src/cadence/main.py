"""Cadence: builds the FastAPI app."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from fastapi import FastAPI
from psycopg_pool import AsyncConnectionPool

from cadence.api import bookings
from cadence.settings import Settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()  # fails fast if invalid
    async with (
        httpx2.AsyncClient(timeout=10) as http,
        AsyncConnectionPool(
            settings.database_url, open=False
        ) as pool,
    ):
        app.state.settings = settings
        app.state.http = http
        app.state.pool = pool
        yield


def create_app() -> FastAPI:
    app = FastAPI(title="Cadence", lifespan=lifespan)
    app.include_router(bookings.router)
    return app


app = create_app()
