"""
CANDY Marketplace — Development Payment Confirmation Coordinator.

NOT PRODUCTION READY.

This coordinator:
- Does not expose HTTP routes.
- Does not read environment credentials.
- Does not create database connections.
- Does not commit database transactions.
- Requires explicit test credentials and HTTP transport.
- Must not be used for real payments.

Provider authentication and transaction integrity depend on
the supplied HTTP transport and trusted server-side execution.
"""

from decimal import Decimal, InvalidOperation
from types import SimpleNamespace

from sqlalchemy import select

from app.services.marketplace_paystack_verification_transport import (
    verify_paystack_transaction_transport,
)

from app.services.marketplace_payment_confirmation_database import (
    prepare_atomic_confirmation,
)


class PaymentCoordinatorError(Exception):
    """Payment coordinator rejected the operation."""


def _amount_to_minor(value):
    """Convert a positive ZAR amount to exact integer cents."""

    if isinstance(value, bool):
        raise PaymentCoordinatorError("Invalid amount.")

    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise PaymentCoordinatorError("Invalid amount.")

    if not amount.is_finite() or amount <= 0:
        raise PaymentCoordinatorError("Invalid amount.")

    cents = amount * Decimal("100")

    if cents != cents.to_integral_value():
        raise PaymentCoordinatorError(
            "Amount has excessive precision."
        )

    return int(cents)


def prepare_verified_paystack_confirmation(
    *,
    session,
    order_model,
    payment_model,
    request,
    secret_key,
    http_get,
):
    """
    Development-only Paystack verification and staging.

    This function does not commit the transaction.

    The supplied HTTP transport must be trustworthy.
    Never accept it from a buyer or public request.
    """

    if session is None:
        raise PaymentCoordinatorError(
            "Database session required."
        )

    if request is None:
        raise PaymentCoordinatorError(
            "Confirmation request required."
        )

    if request.provider != "paystack":
        raise PaymentCoordinatorError(
            "Only Paystack is supported."
        )

    if any(
        type(value) is not int or value <= 0
        for value in (
            request.payment_id,
            request.order_id,
            request.buyer_id,
        )
    ):
        raise PaymentCoordinatorError(
            "Invalid payment identity."
        )

    # Read expected details from database.
    order = session.execute(
        select(order_model).where(
            order_model.id == request.order_id
        )
    ).scalar_one_or_none()

    payment = session.execute(
        select(payment_model).where(
            payment_model.id == request.payment_id
        )
    ).scalar_one_or_none()

    if order is None or payment is None:
        raise PaymentCoordinatorError(
            "Payment or order not found."
        )

    if (
        order.buyer_id != request.buyer_id
        or payment.buyer_id != request.buyer_id
        or payment.order_id != order.id
    ):
        raise PaymentCoordinatorError(
            "Payment ownership mismatch."
        )

    if (
        order.payment_status != "unpaid"
        or payment.status != "pending"
    ):
        raise PaymentCoordinatorError(
            "Payment is not eligible."
        )

    if (
        order.currency != "ZAR"
        or payment.currency != "ZAR"
    ):
        raise PaymentCoordinatorError(
            "Unsupported currency."
        )

    if payment.provider != "paystack":
        raise PaymentCoordinatorError(
            "Incorrect payment provider."
        )

    if (
        payment.transaction_reference
        != request.transaction_reference
    ):
        raise PaymentCoordinatorError(
            "Transaction reference mismatch."
        )

    expected_minor = _amount_to_minor(
        order.total_amount
    )

    if _amount_to_minor(payment.amount) != expected_minor:
        raise PaymentCoordinatorError(
            "Payment amount mismatch."
        )

    # Verification occurs through the existing transport.
    validated = verify_paystack_transaction_transport(
        transaction_reference=payment.transaction_reference,
        expected_amount_minor=expected_minor,
        secret_key=secret_key,
        http_get=http_get,
    )

    # Convert the validated response to the database contract.
    # This object is trusted only within this execution path.
    evidence = SimpleNamespace(
        provider="paystack",
        transaction_reference=validated.reference,
        provider_reference=validated.provider_transaction_id,
        amount=Decimal(validated.amount_minor) / Decimal("100"),
        currency=validated.currency,
        successful=(validated.status == "success"),
    )

    # The database service rechecks identity and status under
    # row locks before staging changes.
    return prepare_atomic_confirmation(
        session=session,
        order_model=order_model,
        payment_model=payment_model,
        request=request,
        verified_provider_result=evidence,
    )
