"""
BLACKPILL_TRUSTED_PAYMENT_PROVIDER_CONTRACT_V1

Trusted payment-provider verification contract.

SECURITY:
- No payment provider is currently connected.
- No real payment is verified.
- No order is marked paid.
- No database records are modified.
- Buyer-supplied success claims are not accepted.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional


class PaymentProviderError(Exception):
    """Base payment-provider exception."""


class PaymentProviderUnavailable(PaymentProviderError):
    """Trusted provider verification is unavailable."""


class PaymentProviderValidationError(PaymentProviderError):
    """Invalid payment-provider verification data."""


@dataclass(frozen=True)
class TrustedPaymentEvidence:
    provider: str
    transaction_reference: str
    provider_reference: str
    amount: Decimal
    currency: str
    successful: bool


def validate_payment_evidence(evidence):
    """
    Validate the structure of trusted payment evidence.

    IMPORTANT:
    This function validates data structure only.

    It does NOT establish that evidence is authentic.

    Authentication must be performed by a trusted
    provider adapter before this function is used.

    This function never updates the database.
    """

    if not isinstance(evidence, TrustedPaymentEvidence):
        raise PaymentProviderValidationError(
            "Invalid trusted payment evidence."
        )

    if evidence.provider not in (
        "paystack",
        "payfast",
    ):
        raise PaymentProviderValidationError(
            "Unsupported payment provider."
        )

    for value in (
        evidence.transaction_reference,
        evidence.provider_reference,
    ):
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > 150
        ):
            raise PaymentProviderValidationError(
                "Invalid payment reference."
            )

    if evidence.currency != "ZAR":
        raise PaymentProviderValidationError(
            "Unsupported payment currency."
        )

    try:
        amount = Decimal(str(evidence.amount))
    except (InvalidOperation, ValueError, TypeError):
        raise PaymentProviderValidationError(
            "Invalid payment amount."
        )

    if (
        not amount.is_finite()
        or amount <= Decimal("0.00")
        or amount > Decimal("9999999999.99")
        or amount != amount.quantize(Decimal("0.01"))
    ):
        raise PaymentProviderValidationError(
            "Invalid payment amount."
        )

    if type(evidence.successful) is not bool:
        raise PaymentProviderValidationError(
            "Invalid verification result."
        )

    return evidence


def verify_payment_with_provider(
    *,
    provider,
    transaction_reference,
):
    """
    Contact the trusted payment provider.

    This implementation deliberately rejects all
    requests until a real provider adapter exists.

    No HTTP requests or database writes occur.
    """

    raise PaymentProviderUnavailable(
        "Trusted payment-provider verification "
        "is not configured."
    )
