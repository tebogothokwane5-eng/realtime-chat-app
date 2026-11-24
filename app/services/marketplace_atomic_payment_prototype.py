"""
BLACKPILL_ATOMIC_PAYMENT_PROTOTYPE_V1

Isolated PostgreSQL transaction inspection prototype.

SECURITY:
- Only blackpill_payment_test is permitted.
- No payment confirmation.
- No payment-provider requests.
- No financial state changes.
- Every inspection transaction is rolled back.
"""

from decimal import Decimal
from sqlalchemy import select, text

from app.models import (
    MarketplaceOrder,
    MarketplacePaymentTransaction,
)


class AtomicPaymentPrototypeError(Exception):
    """Prototype safety or validation failure."""


def inspect_atomic_payment_transaction(
    *,
    session,
    payment_id,
):
    """
    Inspect an isolated test payment under row locks.

    The caller supplies a SQLAlchemy session.

    This function never commits or changes payment
    or order statuses.
    """

    if isinstance(payment_id, bool) or not isinstance(
        payment_id, int
    ) or payment_id <= 0:
        raise AtomicPaymentPrototypeError(
            "Invalid payment ID."
        )

    database = session.execute(
        text("SELECT current_database()")
    ).scalar_one()

    if database != "blackpill_payment_test":
        raise AtomicPaymentPrototypeError(
            "SAFETY STOP: Non-test database rejected."
        )

    try:
        payment_order_id = session.execute(
            select(MarketplacePaymentTransaction.order_id)
            .where(
                MarketplacePaymentTransaction.id == payment_id
            )
        ).scalar_one_or_none()

        if payment_order_id is None:
            raise AtomicPaymentPrototypeError(
                "Payment transaction not found."
            )

        order = session.execute(
            select(MarketplaceOrder)
            .where(
                MarketplaceOrder.id == payment_order_id
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()

        if order is None:
            raise AtomicPaymentPrototypeError(
                "Order not found."
            )

        payment = session.execute(
            select(MarketplacePaymentTransaction)
            .where(
                MarketplacePaymentTransaction.id == payment_id
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()

        if payment is None:
            raise AtomicPaymentPrototypeError(
                "Payment not found."
            )

        if payment.order_id != order.id:
            raise AtomicPaymentPrototypeError(
                "Order relationship mismatch."
            )

        if payment.buyer_id != order.buyer_id:
            raise AtomicPaymentPrototypeError(
                "Buyer ownership mismatch."
            )

        if (
            payment.currency != "ZAR"
            or order.currency != "ZAR"
        ):
            raise AtomicPaymentPrototypeError(
                "Currency mismatch."
            )

        if Decimal(str(payment.amount)) != Decimal(
            str(order.total_amount)
        ):
            raise AtomicPaymentPrototypeError(
                "Payment amount mismatch."
            )

        if payment.status != "pending":
            raise AtomicPaymentPrototypeError(
                "Payment is not pending."
            )

        if order.payment_status != "unpaid":
            raise AtomicPaymentPrototypeError(
                "Order is not unpaid."
            )

        if payment.provider == "test_manual":
            return {
                "payment_id": payment.id,
                "order_id": order.id,
                "provider": payment.provider,
                "eligible_for_confirmation": False,
                "reason": (
                    "Manual test payments cannot "
                    "be confirmed."
                ),
            }

        return {
            "payment_id": payment.id,
            "order_id": order.id,
            "provider": payment.provider,
            "eligible_for_confirmation": False,
            "reason": (
                "Trusted provider verification "
                "is not implemented."
            ),
        }

    finally:
        session.rollback()
