"""
BLACKPILL_SUCCESSFUL_PAYMENT_UNIQUENESS_V1

Prevent multiple successful payment transactions
for the same marketplace order.

This migration must be applied to the isolated
blackpill_checkout_test database first.
"""

from alembic import op


revision = "8d8f20261029"
down_revision = "2bdd4f12f58b"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "uq_marketplace_payment_successful_order",
        "marketplace_payment_transactions",
        ["order_id"],
        unique=True,
        postgresql_where=(
            __import__("sqlalchemy").text(
                "status = 'successful'"
            )
        ),
    )


def downgrade():
    op.drop_index(
        "uq_marketplace_payment_successful_order",
        table_name="marketplace_payment_transactions",
    )
