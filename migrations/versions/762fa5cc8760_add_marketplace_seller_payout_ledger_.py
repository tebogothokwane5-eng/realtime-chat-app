"""add marketplace seller payout ledger tables

Revision ID: 762fa5cc8760
Revises: 9b20261028a1
Create Date: 2026-10-28 12:09:43.281648

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '762fa5cc8760'
down_revision = '9b20261028a1'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('marketplace_seller_payouts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('seller_id', sa.Integer(), nullable=False),
    sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('currency', sa.String(length=3), server_default='ZAR', nullable=False),
    sa.Column('status', sa.String(length=20), server_default='requested', nullable=False),
    sa.Column('request_reference', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('reviewed_by', sa.Integer(), nullable=True),
    sa.Column('payment_reference', sa.String(length=150), nullable=True),
    sa.Column('rejection_reason', sa.Text(), nullable=True),
    sa.CheckConstraint("currency = 'ZAR'", name='ck_marketplace_seller_payout_currency'),
    sa.CheckConstraint("status IN ('requested', 'approved', 'rejected', 'paid')", name='ck_marketplace_seller_payout_status'),
    sa.CheckConstraint('amount > 0', name='ck_marketplace_seller_payout_amount'),
    sa.ForeignKeyConstraint(['reviewed_by'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['seller_id'], ['users.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('payment_reference'),
    sa.UniqueConstraint('request_reference')
    )

    with op.batch_alter_table('marketplace_seller_payouts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_marketplace_seller_payouts_seller_id'), ['seller_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_marketplace_seller_payouts_status'), ['status'], unique=False)

    op.create_table('marketplace_seller_payout_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('payout_id', sa.Integer(), nullable=False),
    sa.Column('order_item_id', sa.Integer(), nullable=False),
    sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('reservation_status', sa.String(length=20), server_default='reserved', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("reservation_status IN ('reserved', 'released', 'settled')", name='ck_marketplace_seller_payout_item_reservation'),
    sa.CheckConstraint('amount > 0', name='ck_marketplace_seller_payout_item_amount'),
    sa.ForeignKeyConstraint(['order_item_id'], ['marketplace_order_items.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['payout_id'], ['marketplace_seller_payouts.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('payout_id', 'order_item_id', name='uq_marketplace_seller_payout_order_item')
    )

    with op.batch_alter_table('marketplace_seller_payout_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_marketplace_seller_payout_items_order_item_id'), ['order_item_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_marketplace_seller_payout_items_payout_id'), ['payout_id'], unique=False)
        batch_op.create_index('uq_marketplace_seller_payout_active_order_item', ['order_item_id'], unique=True, postgresql_where=sa.text("reservation_status IN ('reserved', 'settled')"))


def downgrade():
    with op.batch_alter_table('marketplace_seller_payout_items', schema=None) as batch_op:
        batch_op.drop_index('uq_marketplace_seller_payout_active_order_item', postgresql_where=sa.text("reservation_status IN ('reserved', 'settled')"))
        batch_op.drop_index(batch_op.f('ix_marketplace_seller_payout_items_payout_id'))
        batch_op.drop_index(batch_op.f('ix_marketplace_seller_payout_items_order_item_id'))

    op.drop_table('marketplace_seller_payout_items')

    with op.batch_alter_table('marketplace_seller_payouts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_marketplace_seller_payouts_status'))
        batch_op.drop_index(batch_op.f('ix_marketplace_seller_payouts_seller_id'))

    op.drop_table('marketplace_seller_payouts')

