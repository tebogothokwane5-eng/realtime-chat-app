"""Add marketplace Paystack reconciliation audit table.

Revision ID: c492k20261110
Revises: c49020261110

CANDY_PAYSTACK_RECONCILIATION_AUDIT_MIGRATION_V1
"""

from alembic import op
import sqlalchemy as sa


revision = "c492k20261110"
down_revision = "c49020261110"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "marketplace_payment_reconciliation_audits",

        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
        ),

        sa.Column(
            "payment_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "administrator_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "action",
            sa.String(length=40),
            nullable=False,
            server_default="reconcile",
        ),

        sa.Column(
            "outcome",
            sa.String(length=40),
            nullable=False,
        ),

        sa.Column(
            "previous_status",
            sa.String(length=20),
            nullable=False,
        ),

        sa.Column(
            "resulting_status",
            sa.String(length=20),
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["marketplace_payment_transactions.id"],
            ondelete="RESTRICT",
        ),

        sa.ForeignKeyConstraint(
            ["administrator_id"],
            ["users.id"],
            ondelete="RESTRICT",
        ),

        sa.CheckConstraint(
            "action = 'reconcile'",
            name="ck_marketplace_reconciliation_action",
        ),

        sa.CheckConstraint(
            "outcome IN ("
            "'confirmed', "
            "'already_successful', "
            "'unresolved', "
            "'requires_review', "
            "'rejected', "
            "'error'"
            ")",
            name="ck_marketplace_reconciliation_outcome",
        ),

        sa.CheckConstraint(
            "previous_status IN ("
            "'pending', "
            "'successful', "
            "'failed', "
            "'cancelled'"
            ")",
            name="ck_marketplace_reconciliation_previous_status",
        ),

        sa.CheckConstraint(
            "resulting_status IN ("
            "'pending', "
            "'successful', "
            "'failed', "
            "'cancelled'"
            ")",
            name="ck_marketplace_reconciliation_resulting_status",
        ),
    )

    op.create_index(
        "ix_marketplace_reconciliation_payment_id",
        "marketplace_payment_reconciliation_audits",
        ["payment_id"],
    )

    op.create_index(
        "ix_marketplace_reconciliation_administrator_id",
        "marketplace_payment_reconciliation_audits",
        ["administrator_id"],
    )


def downgrade():
    op.drop_index(
        "ix_marketplace_reconciliation_administrator_id",
        table_name="marketplace_payment_reconciliation_audits",
    )

    op.drop_index(
        "ix_marketplace_reconciliation_payment_id",
        table_name="marketplace_payment_reconciliation_audits",
    )

    op.drop_table(
        "marketplace_payment_reconciliation_audits"
    )
