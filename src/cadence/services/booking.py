"""The booking service: the logic, moved out of HTTP."""

import smtplib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from email.message import EmailMessage

import httpx2
import psycopg
from pydantic import BaseModel


class BookingRequest(BaseModel):
    customer_id: int
    customer_email: str
    provider_id: int
    service_id: int
    start: datetime
    card_token: str


@dataclass(frozen=True, slots=True)
class BookingResult:
    success: bool
    booking_id: int | None = None
    price: Decimal | None = None
    error: str | None = None


def _fail(error: str) -> BookingResult:
    return BookingResult(False, error=error)


class BookingService:
    def __init__(self, config: Mapping[str, str]) -> None:
        self._config = config

    async def create_booking(
        self, req: BookingRequest
    ) -> BookingResult:
        if req.customer_id <= 0:
            return _fail("Bad customer.")
        if req.start < datetime.now(UTC):
            return _fail("In the past.")

        dsn = self._config["DATABASE_URL"]
        conn = psycopg.connect(dsn)
        row = conn.execute(
            "SELECT price, duration_minutes"
            " FROM services WHERE id = %s",
            (req.service_id,),
        ).fetchone()
        if row is None:
            return _fail("No service.")
        price: Decimal = row[0]
        end = req.start + timedelta(minutes=row[1])

        overlap = conn.execute(
            """SELECT count(*) FROM bookings
               WHERE provider_id = %s
                 AND status <> 'cancelled'
                 AND %s < ends_at AND %s > starts_at""",
            (req.provider_id, req.start, end),
        ).fetchone()
        if overlap and overlap[0] > 0:
            return _fail("Slot taken.")

        if req.start.weekday() >= 5:
            price = price * Decimal("1.20")

        key = self._config["STRIPE_KEY"]
        resp = httpx2.post(
            "https://api.stripe.com/v1/charges",
            headers={"Authorization": f"Bearer {key}"},
            data={
                "amount": str(int(price * 100)),
                "currency": "usd",
                "source": req.card_token,
            },
        )
        if resp.status_code != 200:
            return _fail("Declined.")

        booking = conn.execute(
            """INSERT INTO bookings
                 (customer_id, provider_id, service_id,
                  starts_at, ends_at, price, status,
                  charge_id)
               VALUES (%s, %s, %s, %s, %s, %s,
                       'confirmed', %s)
               RETURNING id""",
            (req.customer_id, req.provider_id,
             req.service_id, req.start, end, price,
             resp.json()["id"]),
        ).fetchone()
        conn.commit()
        assert booking is not None

        mail = EmailMessage()
        mail["From"] = "no-reply@cadence.app"
        mail["To"] = req.customer_email
        mail["Subject"] = "Your booking is confirmed"
        mail.set_content(f"See you at {req.start}.")
        host = self._config["SMTP_HOST"]
        with smtplib.SMTP(host) as smtp:
            smtp.send_message(mail)

        return BookingResult(True, booking[0], price)
