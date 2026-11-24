"""Add Paystack initialization recovery fields.

CANDY_PAYSTACK_INITIALIZATION_RECOVERY_MIGRATION_V1

Revision ID: c49020261110
Revises: 073609739851
"""

from alembic import op
import sqlalchemy as sa


revision = "c49020261110"
down_revision = "073609739851"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "marketplace_payment_transactions",
        sa.Column(
            "initialization_status",
            sa.String(length=20),
            nullable=False,
            server_default="not_started",
        ),
    )

    op.add_column(
        "marketplace_payment_transactions",
        sa.Column(
            "authorization_url",
            sa.Text(),
            nullable=True,
        ),
    )

    op.add_column(
        "marketplace_payment_transactions",
        sa.Column(
            "initialized_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_check_constraint(
        "ck_marketplace_payment_initialization_status",
        "marketplace_payment_transactions",
        (
            "initialization_status IN "
            "('not_started', 'initializing', "
            "'initialized', 'failed')"
        ),
    )


def downgrade():
    op.drop_constraint(
        "ck_marketplace_payment_initialization_status",
        "marketplace_payment_transactions",
        type_="check",
    )

    op.drop_column(
        "marketplace_payment_transactions",
        "initialized_at",
    )

    op.drop_column(
        "marketplace_payment_transactions",
        "authorization_url",
    )

    op.drop_column(
        "marketplace_payment_transactions",
        "initialization_status",
    )
