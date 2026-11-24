"""Add group member message read tracking.

Revision ID: 9b20261028a1
Revises: 5184291509e3
"""

from alembic import op
import sqlalchemy as sa

revision = "9b20261028a1"
down_revision = "5184291509e3"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "group_members",
        sa.Column(
            "last_read_message_id",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade():
    op.drop_column(
        "group_members",
        "last_read_message_id",
    )
