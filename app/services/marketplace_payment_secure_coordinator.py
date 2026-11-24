"""
CANDY secure marketplace payment coordinator.

Development-stage security boundary.

This module deliberately rejects payment confirmation until
authenticated provider verification and atomic database
confirmation have been integrated and tested.

Do not treat caller-supplied verification objects as proof
of payment.
"""

from dataclasses import dataclass


class SecurePaymentConfirmationError(Exception):
    """Base exception for secure payment confirmation."""


class SecurePaymentConfirmationUnavailable(
    SecurePaymentConfirmationError
):
    """Raised when trusted confirmation is unavailable."""


class InvalidSecurePaymentRequest(
    SecurePaymentConfirmationError
):
    """Raised when payment confirmation input is invalid."""


@dataclass(frozen=True)
class SecurePaymentConfirmationRequest:
    payment_id: int

    def __post_init__(self):
        if type(self.payment_id) is not int:
            raise InvalidSecurePaymentRequest(
                "Invalid payment identifier."
            )

        if self.payment_id <= 0:
            raise InvalidSecurePaymentRequest(
                "Invalid payment identifier."
            )


def confirm_payment_securely(
    *,
    request: SecurePaymentConfirmationRequest,
):
    """
    Fail-closed confirmation entry point.

    Required future implementation:

    1. Load the payment from trusted database records.
    2. Obtain the expected amount and reference from storage.
    3. Verify the transaction with Paystack server-side.
    4. Lock and revalidate the payment and order.
    5. Commit both updates atomically.
    6. Prevent duplicate successful confirmations.

    This implementation performs no database or provider
    operations and cannot confirm a payment.
    """

    if not isinstance(
        request,
        SecurePaymentConfirmationRequest,
    ):
        raise InvalidSecurePaymentRequest(
            "Invalid confirmation request."
        )

    raise SecurePaymentConfirmationUnavailable(
        "Authenticated payment confirmation is not configured."
    )
