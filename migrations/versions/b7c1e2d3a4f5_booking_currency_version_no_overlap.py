"""booking currency, version and no-overlap rule

Revision ID: b7c1e2d3a4f5
Revises: 45e285777652
"""

import sqlalchemy as sa
from alembic import op

revision = "b7c1e2d3a4f5"
down_revision = "45e285777652"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "bookings",
        sa.Column(
            "currency", sa.String(3),
            nullable=False, server_default="USD",
        ),
    )
    op.add_column(
        "bookings",
        sa.Column(
            "version", sa.Integer(),
            nullable=False, server_default="1",
        ),
    )
    # The last line of defence against double
    # booking: PostgreSQL refuses two live bookings
    # for one provider whose times overlap.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        """
        ALTER TABLE bookings
        ADD CONSTRAINT no_overlapping_bookings
        EXCLUDE USING gist (
            provider_id WITH =,
            tstzrange(starts_at, ends_at) WITH &&
        )
        WHERE (status <> 'cancelled')
        """
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE bookings"
        " DROP CONSTRAINT no_overlapping_bookings"
    )
    op.drop_column("bookings", "version")
    op.drop_column("bookings", "currency")
