"""Add unique pending payment index.

Revision ID: 2bdd4f12f58b
Revises: b72a9a7b6759
Create Date: 2026-10-29 06:58:30 UTC

BLACKPILL_PENDING_PAYMENT_UNIQUE_INDEX_V1
"""

from alembic import op
import sqlalchemy as sa


revision = "2bdd4f12f58b"
down_revision = "b72a9a7b6759"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "uq_marketplace_payment_pending_order_provider",
        "marketplace_payment_transactions",
        ["order_id", "provider"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade():
    op.drop_index(
        "uq_marketplace_payment_pending_order_provider",
        table_name="marketplace_payment_transactions",
    )
