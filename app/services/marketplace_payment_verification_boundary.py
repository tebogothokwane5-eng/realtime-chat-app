"""
BLACKPILL_PAYMENT_VERIFICATION_BOUNDARY_V1

Fail-closed boundary between provider verification
and payment confirmation.

SECURITY:
- No client-supplied payment evidence is trusted.
- No payment authorization tokens are issued.
- No real provider requests.
- No database connections.
- No payment confirmation.
- No financial state changes.

This module is deliberately non-operational until
trusted provider authentication is implemented.
"""

from .marketplace_payment_adapter_registry import (
    PaymentAdapterRegistryError,
    get_payment_verification_adapter,
    verify_payment_using_registry,
)

from .marketplace_trusted_provider_interface import (
    TrustedProviderVerificationUnavailable,
)


class PaymentVerificationBoundaryError(Exception):
    """Payment verification cannot authorize confirmation."""


class PaymentVerificationBoundaryUnavailable(
    PaymentVerificationBoundaryError
):
    """Trusted payment authorization is unavailable."""


def inspect_verification_request(
    *,
    provider,
    transaction_reference,
):
    """
    Validate the request without authenticating payment.

    Returns non-authoritative request metadata only.

    This result must never be used to mark an order paid.
    """

    adapter = get_payment_verification_adapter(
        provider=provider
    )

    if (
        not isinstance(transaction_reference, str)
        or not transaction_reference.strip()
        or len(transaction_reference) > 150
    ):
        raise PaymentAdapterRegistryError(
            "Invalid payment transaction reference."
        )

    return {
        "provider": adapter.provider,
        "reference_format_valid": True,
        "provider_authenticated": False,
        "payment_verified": False,
        "confirmation_authorized": False,
    }


def verify_payment_at_security_boundary(
    *,
    provider,
    transaction_reference,
):
    """
    Attempt trusted verification through the registry.

    The current provider adapters are disabled.

    This function never returns authorization evidence.
    """

    inspect_verification_request(
        provider=provider,
        transaction_reference=transaction_reference,
    )

    try:
        verify_payment_using_registry(
            provider=provider,
            transaction_reference=transaction_reference,
        )

    except TrustedProviderVerificationUnavailable as exc:
        raise PaymentVerificationBoundaryUnavailable(
            "Trusted payment-provider verification "
            "is not available."
        ) from exc

    raise PaymentVerificationBoundaryUnavailable(
        "Payment confirmation authorization "
        "is not implemented."
    )


def authorize_payment_confirmation(
    *,
    payment_id,
    trusted_evidence=None,
):
    """
    Deliberately disabled confirmation authorization.

    Caller-provided evidence, including an instance of
    AuthenticatedProviderResult, is not proof of payment.

    No payment confirmation service is called.
    """

    raise PaymentVerificationBoundaryUnavailable(
        "Payment confirmation authorization "
        "is disabled until authenticated provider "
        "verification is implemented."
    )
