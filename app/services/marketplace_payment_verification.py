"""
BLACKPILL_PAYMENT_VERIFICATION_SERVICE_V1

Fail-closed payment verification foundation.

This module does NOT confirm payments.

A trusted payment-provider adapter must be implemented
and independently tested before payment confirmation
can be enabled.

No public API routes are registered here.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from sqlalchemy import select

from app.extensions import db
from app.models import (
    MarketplaceOrder,
    MarketplacePaymentTransaction,
)


class PaymentVerificationError(Exception):
    """Base payment verification exception."""


class PaymentVerificationRejected(PaymentVerificationError):
    """Payment verification was rejected."""


@dataclass(frozen=True)
class PaymentVerificationResult:
    payment_id: int
    order_id: int
    transaction_reference: str
    verified: bool
    reason: str


def inspect_payment_for_verification(
    *,
    payment_id,
    transaction_reference,
    expected_amount,
    expected_currency,
):
    """
    Validate a payment against stored database records.

    IMPORTANT:
    - Does not trust client-reported payment success.
    - Does not contact a payment provider.
    - Does not mark a transaction successful.
    - Does not mark an order paid.
    - Does not commit database changes.
    - Always rejects payment confirmation.

    Caller must manage the transaction lifecycle.
    """

    if (
        isinstance(payment_id, bool)
        or not isinstance(payment_id, int)
        or payment_id <= 0
    ):
        raise PaymentVerificationRejected(
            "Invalid payment ID."
        )

    if (
        not isinstance(transaction_reference, str)
        or not transaction_reference
        or len(transaction_reference) > 100
    ):
        raise PaymentVerificationRejected(
            "Invalid transaction reference."
        )

    if expected_currency != "ZAR":
        raise PaymentVerificationRejected(
            "Unsupported payment currency."
        )

    try:
        amount = Decimal(str(expected_amount))
    except (InvalidOperation, ValueError, TypeError):
        raise PaymentVerificationRejected(
            "Invalid payment amount."
        )

    if (
        not amount.is_finite()
        or amount <= Decimal("0.00")
        or amount > Decimal("9999999999.99")
        or amount != amount.quantize(Decimal("0.01"))
    ):
        raise PaymentVerificationRejected(
            "Invalid payment amount."
        )

    # Read the payment's order ID without acquiring a row lock.
    # Lock the order first, matching payment initialization.
    # Then lock and refresh the payment record.
    #
    # This function performs no database writes.
    payment_order_id = db.session.execute(
        select(MarketplacePaymentTransaction.order_id)
        .where(
            MarketplacePaymentTransaction.id == payment_id
        )
    ).scalar_one_or_none()

    if payment_order_id is None:
        raise PaymentVerificationRejected(
            "Payment transaction not found."
        )

    order = db.session.execute(
        select(MarketplaceOrder)
        .where(
            MarketplaceOrder.id == payment_order_id
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()

    if order is None:
        raise PaymentVerificationRejected(
            "Associated order not found."
        )

    payment = db.session.execute(
        select(MarketplacePaymentTransaction)
        .where(
            MarketplacePaymentTransaction.id == payment_id
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()

    if payment is None:
        raise PaymentVerificationRejected(
            "Payment transaction not found."
        )

    if payment.order_id != order.id:
        raise PaymentVerificationRejected(
            "Payment order changed during verification."
        )

    if payment.transaction_reference != transaction_reference:
        raise PaymentVerificationRejected(
            "Transaction reference mismatch."
        )

    if payment.buyer_id != order.buyer_id:
        raise PaymentVerificationRejected(
            "Payment buyer mismatch."
        )

    if (
        Decimal(str(payment.amount)) != amount
        or Decimal(str(order.total_amount)) != amount
    ):
        raise PaymentVerificationRejected(
            "Payment amount mismatch."
        )

    if (
        payment.currency != "ZAR"
        or order.currency != "ZAR"
    ):
        raise PaymentVerificationRejected(
            "Payment currency mismatch."
        )

    if payment.status != "pending":
        raise PaymentVerificationRejected(
            "Payment is not pending."
        )

    if order.payment_status != "unpaid":
        raise PaymentVerificationRejected(
            "Order is not unpaid."
        )

    if payment.provider == "test_manual":
        return PaymentVerificationResult(
            payment_id=payment.id,
            order_id=order.id,
            transaction_reference=payment.transaction_reference,
            verified=False,
            reason=(
                "Manual test payments cannot be "
                "confirmed as real payments."
            ),
        )

    return PaymentVerificationResult(
        payment_id=payment.id,
        order_id=order.id,
        transaction_reference=payment.transaction_reference,
        verified=False,
        reason=(
            "Trusted payment-provider verification "
            "is not implemented."
        ),
    )
