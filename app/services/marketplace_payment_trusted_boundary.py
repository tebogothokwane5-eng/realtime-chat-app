"""
CANDY Marketplace — Trusted Payment Verification Boundary.

DEVELOPMENT ONLY.

Production payment verification is deliberately unavailable.

This module does not:
- Connect to Paystack.
- Read environment credentials.
- Connect to a database.
- Modify payment records.
- Register Flask routes.
- Enable payment confirmation.

A production implementation must establish an authenticated
server-to-provider verification channel before returning evidence.
"""


class TrustedPaymentBoundaryError(Exception):
    """Base payment verification boundary error."""


class TrustedPaymentVerificationUnavailable(
    TrustedPaymentBoundaryError
):
    """Trusted provider verification is not configured."""


def verify_trusted_paystack_payment(
    *,
    transaction_reference,
    expected_amount_minor,
):
    """
    Fail closed until trusted provider verification is implemented.

    Caller-controlled HTTP transports and credentials are not accepted.
    """

    raise TrustedPaymentVerificationUnavailable(
        "Trusted Paystack verification is not configured."
    )
