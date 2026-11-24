"""
CANDY Marketplace — Production-Facing Payment Coordinator.

SECURITY STATUS: DISABLED.

This component is a fail-closed placeholder, not a production-ready
payment implementation.

It does not:
- Accept HTTP transport injection.
- Accept provider credentials.
- Accept caller-supplied payment evidence.
- Connect to PostgreSQL.
- Commit database transactions.
- Register HTTP routes.
- Activate payment processing.

The trusted verification boundary currently rejects all requests.
"""

from app.services.marketplace_payment_trusted_boundary import (
    verify_trusted_paystack_payment,
    TrustedPaymentVerificationUnavailable,
)


class ProductionPaymentConfirmationUnavailable(Exception):
    """Production payment confirmation is unavailable."""


def confirm_marketplace_payment_production(
    *,
    transaction_reference,
    expected_amount_minor,
):
    """
    Fail closed until trusted verification and database transaction
    orchestration have been implemented and tested.
    """

    try:
        verify_trusted_paystack_payment(
            transaction_reference=transaction_reference,
            expected_amount_minor=expected_amount_minor,
        )
    except TrustedPaymentVerificationUnavailable as exc:
        raise ProductionPaymentConfirmationUnavailable(
            "Production payment confirmation is not configured."
        ) from exc

    # Defense in depth: even if verification unexpectedly returns,
    # payment confirmation must remain unavailable.
    raise ProductionPaymentConfirmationUnavailable(
        "Production payment confirmation is disabled."
    )
