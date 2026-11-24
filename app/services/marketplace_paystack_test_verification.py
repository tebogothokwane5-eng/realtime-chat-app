"""
CANDY Marketplace — Integrated Paystack Test Verification.

DEVELOPMENT ONLY.

This service retrieves a test credential from server-side
configuration and delegates verification to the HTTPS adapter.

Do not connect it to public routes or production confirmation.

This module does not:
- Accept caller-supplied credentials.
- Accept caller-supplied HTTP transports.
- Connect to PostgreSQL.
- Modify orders or payments.
- Register Flask routes.
- Enable production payments.

Calling the verification function can contact Paystack's test API.
Tests must isolate the HTTPS adapter to prevent real requests.
"""

from app.services.marketplace_paystack_test_credentials import (
    get_paystack_test_secret,
    PaystackTestCredentialError,
)

from app.services.marketplace_paystack_https_adapter import (
    verify_paystack_https_test,
    PaystackHTTPSAdapterError,
)


class PaystackTestVerificationError(Exception):
    """Test payment verification could not be completed."""


def verify_paystack_test_transaction(
    *,
    transaction_reference,
    expected_amount_minor,
):
    """
    Verify a Paystack test transaction using server-side credentials.

    This function must only be called by trusted server-side code.
    """

    try:
        secret = get_paystack_test_secret()

        return verify_paystack_https_test(
            transaction_reference=transaction_reference,
            expected_amount_minor=expected_amount_minor,
            secret_key=secret,
        )

    except (
        PaystackTestCredentialError,
        PaystackHTTPSAdapterError,
    ) as exc:
        raise PaystackTestVerificationError(
            "Paystack test verification is unavailable."
        ) from exc
