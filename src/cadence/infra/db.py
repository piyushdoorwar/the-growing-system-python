"""Tables, mapped with SQLAlchemy 2."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)
from sqlalchemy.types import DateTime


class Base(DeclarativeBase):
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        Decimal: Numeric(10, 2),
    }


class LocationRow(Base):
    __tablename__ = "locations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    region: Mapped[str] = mapped_column(String(2))
    currency: Mapped[str] = mapped_column(String(3))


class ServiceRow(Base):
    __tablename__ = "services"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(30))
    duration_minutes: Mapped[int]
    price: Mapped[Decimal]


class CustomerRow(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(200))
    is_member: Mapped[bool] = mapped_column(default=False)
    corporate_id: Mapped[int | None]


class BookingRow(Base):
    __tablename__ = "bookings"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id")
    )
    provider_id: Mapped[int]
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id")
    )
    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id")
    )
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    price: Mapped[Decimal]
    currency: Mapped[str] = mapped_column(
        String(3), default="USD"
    )
    status: Mapped[str] = mapped_column(String(20))
    charge_id: Mapped[str] = mapped_column(String(100))
    # Optimistic concurrency: every UPDATE checks
    # and bumps this; a stale writer gets an error.
    version: Mapped[int] = mapped_column(default=1)

    # Lazy by default. In async code, touching it
    # without loading it first raises. Good.
    customer: Mapped[CustomerRow] = relationship(
        lazy="raise"
    )

    __table_args__ = (
        Index("ix_bookings_provider_start",
              "provider_id", "starts_at"),
    )
    __mapper_args__ = {"version_id_col": version}


class OutboxRow(Base):
    __tablename__ = "outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    topic: Mapped[str] = mapped_column(String(100))
    payload: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime]
    sent_at: Mapped[datetime | None]
    attempts: Mapped[int] = mapped_column(default=0)

    __table_args__ = (
        Index("ix_outbox_unsent", "id",
              postgresql_where="sent_at IS NULL"),
    )
