"""Typed configuration, validated at startup."""

from decimal import Decimal

from pydantic import SecretStr
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CADENCE_", env_file=".env"
    )

    # e.g. postgresql+asyncpg://cadence@db/cadence
    database_url: str
    stripe_key: SecretStr
    razorpay_key_id: str = ""
    razorpay_secret: SecretStr = SecretStr("")
    smtp_host: str = "localhost"
    default_currency: str = "USD"
    deposit_percent: Decimal = Decimal("0.25")
    max_retries: int = 3
