"""
BLACKPILL_PAYMENT_ADAPTER_REGISTRY_V1

Controlled selection of payment verification adapters.

SECURITY:
- Only explicitly supported providers are accepted.
- No dynamic imports.
- No arbitrary class loading.
- No network requests.
- No database connections.
- No payment confirmation.
"""

from types import MappingProxyType

from .marketplace_paystack_adapter import (
    PaystackVerificationAdapter,
)

from .marketplace_payfast_adapter import (
    PayFastVerificationAdapter,
)

from .marketplace_trusted_provider_interface import (
    SUPPORTED_PAYMENT_PROVIDERS,
    TrustedProviderVerificationUnavailable,
)


class PaymentAdapterRegistryError(ValueError):
    """Invalid or unsupported payment provider."""


_ADAPTER_CLASSES = MappingProxyType({
    "paystack": PaystackVerificationAdapter,
    "payfast": PayFastVerificationAdapter,
})


def get_supported_payment_providers():
    """
    Return the immutable set of supported providers.
    """

    return SUPPORTED_PAYMENT_PROVIDERS


def get_payment_verification_adapter(*, provider):
    """
    Return the verification adapter for a supported provider.

    Provider names must match the allowlist exactly.

    This function does not authenticate a payment.
    """

    if not isinstance(provider, str):
        raise PaymentAdapterRegistryError(
            "Payment provider must be a string."
        )

    if provider not in SUPPORTED_PAYMENT_PROVIDERS:
        raise PaymentAdapterRegistryError(
            "Unsupported payment provider."
        )

    adapter_class = _ADAPTER_CLASSES.get(provider)

    if adapter_class is None:
        raise PaymentAdapterRegistryError(
            "Payment provider adapter unavailable."
        )

    adapter = adapter_class()

    if adapter.provider != provider:
        raise PaymentAdapterRegistryError(
            "Payment provider identity mismatch."
        )

    return adapter


def verify_payment_using_registry(
    *,
    provider,
    transaction_reference,
):
    """
    Route a verification request to the selected adapter.

    Real provider verification remains disabled.

    No database writes or payment confirmation occur.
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

    return adapter.verify_transaction(
        transaction_reference=transaction_reference
    )
