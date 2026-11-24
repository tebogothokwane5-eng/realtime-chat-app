"""
CANDY server-controlled Paystack verification.

Development-only, fail-closed implementation.

No provider requests, database operations, or payment confirmation.
"""

from .marketplace_paystack_trusted_interface import (
    TrustedPaystackVerificationRequest,
    TrustedPaystackVerificationUnavailable,
    verify_trusted_paystack_transaction,
)


class ServerPaymentVerificationError(Exception):
    """Base server verification error."""


class ServerPaymentVerificationUnavailable(
    ServerPaymentVerificationError
):
    """Trusted provider verification is unavailable."""


def verify_marketplace_payment_server_side(
    *,
    transaction_reference: str,
    expected_amount_minor: int,
    currency: str = "ZAR",
):
    """
    Validate a payment verification request.

    The trusted provider boundary remains unavailable.

    No caller-controlled secret key or HTTP transport is accepted.
    """

    request = TrustedPaystackVerificationRequest(
        transaction_reference=transaction_reference,
        expected_amount_minor=expected_amount_minor,
        currency=currency,
    )

    try:
        verify_trusted_paystack_transaction(
            request=request,
        )

    except TrustedPaystackVerificationUnavailable:
        raise ServerPaymentVerificationUnavailable(
            "Authenticated provider verification is unavailable."
        ) from None

    # Never return a caller-constructible verification result
    # as payment authorization.
    raise ServerPaymentVerificationUnavailable(
        "Payment confirmation is not enabled."
    )
