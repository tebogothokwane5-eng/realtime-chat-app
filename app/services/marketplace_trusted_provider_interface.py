"""
BLACKPILL_TRUSTED_PROVIDER_INTERFACE_V1

Future payment-provider verification contract.

SECURITY:
- No real payment-provider connections.
- No HTTP requests.
- No database connections.
- No payment confirmation.
- No financial state changes.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


SUPPORTED_PAYMENT_PROVIDERS = frozenset({
    "paystack",
    "payfast",
})


class TrustedProviderVerificationUnavailable(Exception):
    """Trusted payment verification is unavailable."""


@dataclass(frozen=True)
class ProviderVerificationRequirements:
    provider_authentication_required: bool = True
    transaction_reference_required: bool = True
    provider_reference_required: bool = True
    amount_verification_required: bool = True
    currency_verification_required: bool = True
    successful_status_required: bool = True
    replay_protection_required: bool = True
    idempotency_required: bool = True
    audit_record_required: bool = True
    fail_closed_required: bool = True


@dataclass(frozen=True)
class AuthenticatedProviderResult:
    """
    Structure for a future authenticated provider result.

    IMPORTANT:
    Creating this object does not authenticate its contents.

    Only a separately implemented and independently tested
    trusted provider adapter may establish authenticity.
    """

    provider: str
    transaction_reference: str
    provider_reference: str
    amount: Decimal
    currency: str
    successful: bool


class TrustedPaymentProviderAdapter(Protocol):
    """
    Contract for a future trusted provider adapter.
    """

    def verify_transaction(
        self,
        *,
        transaction_reference: str,
    ) -> AuthenticatedProviderResult:
        ...


def get_provider_verification_requirements():
    """
    Return immutable verification requirements.
    """

    return ProviderVerificationRequirements()


def verify_trusted_provider_transaction(
    *,
    provider,
    transaction_reference,
):
    """
    Future trusted payment verification entry point.

    Deliberately disabled.

    This function must not accept user-supplied evidence
    as proof of payment.

    No provider requests or database writes occur.
    """

    raise TrustedProviderVerificationUnavailable(
        "Trusted payment-provider authentication "
        "has not been implemented."
    )
