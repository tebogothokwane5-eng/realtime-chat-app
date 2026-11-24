"""allow deleted marketplace products

Revision ID: d4fa27c63661
Revises: be2dfe7a19a4
Create Date: 2026-10-23 23:52:06.803671

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd4fa27c63661'
down_revision = 'be2dfe7a19a4'
branch_labels = None
depends_on = None



# BLACKPILL_MARKETPLACE_SOFT_DELETE_MIGRATION_V1

def upgrade():
    """Allow available, sold and deleted product statuses."""

    op.drop_constraint(
        "ck_marketplace_products_status",
        "marketplace_products",
        type_="check"
    )

    op.create_check_constraint(
        "ck_marketplace_products_status",
        "marketplace_products",
        "status IN ('available', 'sold', 'deleted')"
    )


def downgrade():
    """Restore the original Marketplace status constraint."""

    connection = op.get_bind()

    deleted_count = connection.execute(
        sa.text(
            "SELECT COUNT(*) FROM marketplace_products "
            "WHERE status = 'deleted'"
        )
    ).scalar()

    if deleted_count:
        raise RuntimeError(
            "Cannot downgrade while deleted Marketplace "
            "products exist. Restore or handle those records first."
        )

    op.drop_constraint(
        "ck_marketplace_products_status",
        "marketplace_products",
        type_="check"
    )

    op.create_check_constraint(
        "ck_marketplace_products_status",
        "marketplace_products",
        "status IN ('available', 'sold')"
    )
