"""Cadence, the weekend version."""

import os
import smtplib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from email.message import EmailMessage

import httpx2
import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()


class BookingRequest(BaseModel):
    customer_id: int
    customer_email: str
    provider_id: int
    service_id: int
    start: datetime
    card_token: str


@app.post("/api/bookings")
async def create_booking(req: BookingRequest):
    # ---- validate ----
    if req.customer_id <= 0:
        raise HTTPException(400, "Bad customer.")
    if req.service_id <= 0:
        raise HTTPException(400, "Bad service.")
    if req.start < datetime.now(UTC):
        raise HTTPException(400, "In the past.")

    conn = psycopg.connect(os.environ["DATABASE_URL"])

    # ---- look up the service: duration and price ----
    row = conn.execute(
        "SELECT price, duration_minutes"
        " FROM services WHERE id = %s",
        (req.service_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "No such service.")
    price: Decimal = row[0]
    end = req.start + timedelta(minutes=row[1])

    # ---- check the provider is free ----
    overlap = conn.execute(
        """SELECT count(*) FROM bookings
           WHERE provider_id = %s
             AND status <> 'cancelled'
             AND %s < ends_at AND %s > starts_at""",
        (req.provider_id, req.start, end),
    ).fetchone()
    if overlap and overlap[0] > 0:
        raise HTTPException(409, "Slot taken.")

    # ---- peak pricing: 20% more on weekends ----
    if req.start.weekday() >= 5:
        price = price * Decimal("1.20")

    # ---- charge the card via Stripe ----
    resp = httpx2.post(
        "https://api.stripe.com/v1/charges",
        headers={
            "Authorization":
                f"Bearer {os.environ['STRIPE_KEY']}"
        },
        data={
            "amount": str(int(price * 100)),
            "currency": "usd",
            "source": req.card_token,
        },
    )
    if resp.status_code != 200:
        raise HTTPException(402, "Card declined.")
    charge_id = resp.json()["id"]

    # ---- write the booking ----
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
         charge_id),
    ).fetchone()
    conn.commit()
    assert booking is not None
    booking_id = booking[0]

    # ---- send the confirmation email ----
    mail = EmailMessage()
    mail["From"] = "no-reply@cadence.app"
    mail["To"] = req.customer_email
    mail["Subject"] = "Your booking is confirmed"
    mail.set_content(
        f"See you at {req.start}."
        f" You were charged ${price:.2f}."
    )
    with smtplib.SMTP(os.environ["SMTP_HOST"]) as smtp:
        smtp.send_message(mail)

    return {"id": booking_id, "price": price}
