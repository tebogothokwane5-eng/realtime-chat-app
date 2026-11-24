"""
BLACKPILL_PAYMENT_CONFIRMATION_FOUNDATION_V1

Secure marketplace payment confirmation foundation.

SECURITY GUARANTEES:

1. Buyer-supplied success claims cannot confirm payments.
2. A TrustedPaymentEvidence object alone is not proof of payment.
3. Real provider authentication is required.
4. Payment and order updates are disabled.
5. Seller balances are not modified.
6. Refunds and withdrawals are not enabled.

This module deliberately fails closed.
"""


class PaymentConfirmationError(Exception):
    """Base payment confirmation exception."""


class PaymentConfirmationUnavailable(PaymentConfirmationError):
    """Trusted payment confirmation is not configured."""


class PaymentConfirmationRejected(PaymentConfirmationError):
    """Payment confirmation request was rejected."""


def confirm_marketplace_payment(
    *,
    payment_id,
    trusted_evidence=None,
):
    """
    Confirm a marketplace payment.

    CURRENT STATUS:
    DISABLED.

    Future implementation must:

    - Authenticate the provider independently.
    - Never accept buyer-reported success.
    - Lock the order before the payment.
    - Verify the transaction reference.
    - Verify the provider reference.
    - Verify buyer and order ownership.
    - Verify the exact amount and currency.
    - Require a pending payment and unpaid order.
    - Perform both status updates atomically.
    - Handle duplicate confirmations idempotently.
    - Prevent multiple successful payments per order.
    - Preserve an auditable verification record.

    IMPORTANT:

    The trusted_evidence argument is not an
    authentication mechanism.

    No database operations are performed here.
    """

    raise PaymentConfirmationUnavailable(
        "Trusted marketplace payment confirmation "
        "is not configured."
    )


# BLACKPILL_PAYMENT_CONFIRMATION_PREFLIGHT_V1

from decimal import Decimal, InvalidOperation

from app.services.marketplace_payment_provider import (
    TrustedPaymentEvidence,
    validate_payment_evidence,
    PaymentProviderValidationError,
)


def validate_payment_confirmation_preflight(
    *,
    payment,
    order,
    evidence,
):
    """
    Validate payment confirmation prerequisites.

    SECURITY:

    This function performs validation only.

    It does not authenticate payment-provider evidence.
    It does not query or lock database records.
    It does not modify payment or order objects.
    It does not commit transactions.
    It does not confirm payments.

    The caller must independently authenticate evidence
    through a real payment-provider adapter.

    This function must not be treated as authorization
    to mark an order paid.
    """

    if not isinstance(evidence, TrustedPaymentEvidence):
        raise PaymentConfirmationRejected(
            "Invalid payment evidence."
        )

    try:
        validate_payment_evidence(evidence)

    except PaymentProviderValidationError as exc:
        raise PaymentConfirmationRejected(
            "Payment evidence validation failed."
        ) from exc

    if payment is None or order is None:
        raise PaymentConfirmationRejected(
            "Payment or order is missing."
        )

    if (
        isinstance(payment.id, bool)
        or isinstance(order.id, bool)
        or not isinstance(payment.id, int)
        or not isinstance(order.id, int)
        or payment.id <= 0
        or order.id <= 0
    ):
        raise PaymentConfirmationRejected(
            "Invalid payment or order identity."
        )

    if payment.order_id != order.id:
        raise PaymentConfirmationRejected(
            "Payment order mismatch."
        )

    if payment.buyer_id != order.buyer_id:
        raise PaymentConfirmationRejected(
            "Payment buyer mismatch."
        )

    if payment.provider == "test_manual":
        raise PaymentConfirmationRejected(
            "Manual test payments cannot be confirmed."
        )

    if payment.provider != evidence.provider:
        raise PaymentConfirmationRejected(
            "Payment provider mismatch."
        )

    if (
        payment.transaction_reference
        != evidence.transaction_reference
    ):
        raise PaymentConfirmationRejected(
            "Transaction reference mismatch."
        )

    if (
        payment.provider_reference is not None
        and payment.provider_reference
        != evidence.provider_reference
    ):
        raise PaymentConfirmationRejected(
            "Provider reference mismatch."
        )

    if (
        payment.currency != "ZAR"
        or order.currency != "ZAR"
        or evidence.currency != "ZAR"
    ):
        raise PaymentConfirmationRejected(
            "Payment currency mismatch."
        )

    try:
        payment_amount = Decimal(str(payment.amount))
        order_amount = Decimal(str(order.total_amount))
        evidence_amount = Decimal(str(evidence.amount))

    except (InvalidOperation, ValueError, TypeError):
        raise PaymentConfirmationRejected(
            "Invalid payment amount."
        )

    if (
        not payment_amount.is_finite()
        or not order_amount.is_finite()
        or not evidence_amount.is_finite()
        or payment_amount <= Decimal("0.00")
        or payment_amount != order_amount
        or payment_amount != evidence_amount
    ):
        raise PaymentConfirmationRejected(
            "Payment amount mismatch."
        )

    if payment.status != "pending":
        raise PaymentConfirmationRejected(
            "Payment is not pending."
        )

    if order.payment_status != "unpaid":
        raise PaymentConfirmationRejected(
            "Order is not unpaid."
        )

    if evidence.successful is not True:
        raise PaymentConfirmationRejected(
            "Provider evidence does not indicate success."
        )

    return True

# BLACKPILL_PAYMENT_PREFLIGHT_HARDENING_V1
