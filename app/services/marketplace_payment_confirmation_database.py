"""
CANDY Marketplace — Payment Confirmation Database Component

DEVELOPMENT ONLY — NOT PRODUCTION READY.

This internal component does not authenticate payment providers.
It must never be exposed directly to routes, webhooks, or buyers.

The caller must:
- Obtain independently authenticated provider verification.
- Enforce the trusted-verification boundary.
- Own the database transaction.
- Handle rollback and uncertain commit outcomes.
- Ensure database-level uniqueness and concurrency safety.

No database connections occur during import.
"""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select


class PaymentDatabaseConfirmationError(Exception):
    """Base database confirmation error."""


class PaymentDatabaseConfirmationRejected(
    PaymentDatabaseConfirmationError
):
    """Payment confirmation rejected."""


def _money(value):
    """Normalize a monetary value to an exact Decimal."""

    if isinstance(value, bool):
        raise PaymentDatabaseConfirmationRejected(
            "Invalid monetary value."
        )

    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise PaymentDatabaseConfirmationRejected(
            "Invalid monetary value."
        )

    if not amount.is_finite():
        raise PaymentDatabaseConfirmationRejected(
            "Non-finite monetary value."
        )

    if amount <= 0:
        raise PaymentDatabaseConfirmationRejected(
            "Payment amount must be positive."
        )

    if amount.as_tuple().exponent < -2:
        raise PaymentDatabaseConfirmationRejected(
            "Payment amount has excessive precision."
        )

    return amount


def prepare_atomic_confirmation(
    *,
    session,
    order_model,
    payment_model,
    request,
    verified_provider_result,
):
    """
    Stage payment and order status changes.

    INTERNAL DEVELOPMENT COMPONENT ONLY.

    WARNING:
    verified_provider_result is NOT authenticated here.
    Do not call this function from production application
    code until a trusted verification boundary exists.

    This function does not commit the transaction.
    """

    if session is None:
        raise PaymentDatabaseConfirmationRejected(
            "Database session required."
        )

    if order_model is None or payment_model is None:
        raise PaymentDatabaseConfirmationRejected(
            "Payment models required."
        )

    if request is None or verified_provider_result is None:
        raise PaymentDatabaseConfirmationRejected(
            "Confirmation request and verification required."
        )

    identifiers = (
        request.payment_id,
        request.order_id,
        request.buyer_id,
    )

    if any(
        type(value) is not int or value <= 0
        for value in identifiers
    ):
        raise PaymentDatabaseConfirmationRejected(
            "Invalid payment identity."
        )

    if request.provider not in ("paystack", "payfast"):
        raise PaymentDatabaseConfirmationRejected(
            "Unsupported payment provider."
        )

    if (
        not isinstance(request.transaction_reference, str)
        or not request.transaction_reference.strip()
    ):
        raise PaymentDatabaseConfirmationRejected(
            "Invalid transaction reference."
        )

    # Lock order first to serialize confirmation attempts.
    order = session.execute(
        select(order_model)
        .where(order_model.id == request.order_id)
        .with_for_update()
    ).scalar_one_or_none()

    if order is None:
        raise PaymentDatabaseConfirmationRejected(
            "Order not found."
        )

    if order.buyer_id != request.buyer_id:
        raise PaymentDatabaseConfirmationRejected(
            "Order ownership mismatch."
        )

    if order.payment_status != "unpaid":
        raise PaymentDatabaseConfirmationRejected(
            "Order is not unpaid."
        )

    if order.currency != "ZAR":
        raise PaymentDatabaseConfirmationRejected(
            "Unsupported order currency."
        )

    # Lock payment after order.
    payment = session.execute(
        select(payment_model)
        .where(payment_model.id == request.payment_id)
        .with_for_update()
    ).scalar_one_or_none()

    if payment is None:
        raise PaymentDatabaseConfirmationRejected(
            "Payment not found."
        )

    if (
        payment.order_id != order.id
        or payment.buyer_id != request.buyer_id
    ):
        raise PaymentDatabaseConfirmationRejected(
            "Payment ownership mismatch."
        )

    if payment.status != "pending":
        raise PaymentDatabaseConfirmationRejected(
            "Payment is not pending."
        )

    if payment.provider != request.provider:
        raise PaymentDatabaseConfirmationRejected(
            "Payment provider mismatch."
        )

    if (
        payment.transaction_reference
        != request.transaction_reference
    ):
        raise PaymentDatabaseConfirmationRejected(
            "Transaction reference mismatch."
        )

    if payment.currency != order.currency:
        raise PaymentDatabaseConfirmationRejected(
            "Payment currency mismatch."
        )

    expected_amount = _money(order.total_amount)

    if _money(payment.amount) != expected_amount:
        raise PaymentDatabaseConfirmationRejected(
            "Payment amount mismatch."
        )

    evidence = verified_provider_result

    if not evidence.successful:
        raise PaymentDatabaseConfirmationRejected(
            "Provider has not confirmed payment."
        )

    if evidence.provider != payment.provider:
        raise PaymentDatabaseConfirmationRejected(
            "Verified provider mismatch."
        )

    if (
        evidence.transaction_reference
        != payment.transaction_reference
    ):
        raise PaymentDatabaseConfirmationRejected(
            "Verified transaction reference mismatch."
        )

    if evidence.currency != payment.currency:
        raise PaymentDatabaseConfirmationRejected(
            "Verified currency mismatch."
        )

    if _money(evidence.amount) != expected_amount:
        raise PaymentDatabaseConfirmationRejected(
            "Verified amount mismatch."
        )

    provider_reference = evidence.provider_reference

    if (
        not isinstance(provider_reference, str)
        or not provider_reference.strip()
        or len(provider_reference) > 150
    ):
        raise PaymentDatabaseConfirmationRejected(
            "Invalid provider reference."
        )

    # Check for a previous successful payment.
    existing = session.execute(
        select(payment_model.id)
        .where(
            payment_model.order_id == order.id,
            payment_model.status == "successful",
            payment_model.id != payment.id,
        )
        .limit(1)
    ).scalar_one_or_none()

    if existing is not None:
        raise PaymentDatabaseConfirmationRejected(
            "Another successful payment exists."
        )

    # Stage both changes in the same session transaction.
    payment.status = "successful"
    payment.provider_reference = provider_reference
    payment.verified_at = datetime.now(timezone.utc)

    order.payment_status = "paid"

    return {
        "payment_id": payment.id,
        "order_id": order.id,
        "status": "staged",
    }
