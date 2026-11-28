"""Cadence: builds the FastAPI app."""

from fastapi import FastAPI

from cadence.api import bookings

app = FastAPI(title="Cadence")
app.include_router(bookings.router)
