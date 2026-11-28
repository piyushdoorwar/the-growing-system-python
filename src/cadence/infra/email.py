"""Email notifications over SMTP."""

import asyncio
import smtplib
from email.message import EmailMessage

from cadence.domain import Customer


class EmailNotifier:
    def __init__(self, smtp_host: str) -> None:
        self._host = smtp_host

    async def send(
        self, customer: Customer, subject: str,
        body: str,
    ) -> None:
        mail = EmailMessage()
        mail["From"] = "no-reply@cadence.app"
        mail["To"] = customer.email
        mail["Subject"] = subject
        mail.set_content(body)
        # smtplib blocks. Give it a thread, not
        # the event loop.
        await asyncio.to_thread(self._send, mail)

    def _send(self, mail: EmailMessage) -> None:
        with smtplib.SMTP(self._host) as smtp:
            smtp.send_message(mail)
