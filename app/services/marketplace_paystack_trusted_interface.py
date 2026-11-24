"""
CANDY trusted Paystack verification interface.

Development-stage contract only.

This module does not authenticate transactions, contact Paystack,
access a database, or authorize payment confirmation.

Production verification remains unavailable.
"""

from dataclasses import dataclass
from decimal import Decimal


class TrustedPaystackInterfaceError(Exception):
    """Base error for the trusted verification interface."""


class TrustedPaystackVerificationUnavailable(
    TrustedPaystackInterfaceError
):
    """Raised when trusted verification is not implemented."""


class InvalidTrustedPaystackRequest(
    TrustedPaystackInterfaceError
):
    """Raised when verification inputs are invalid."""


@dataclass(frozen=True)
class TrustedPaystackVerificationRequest:
    transaction_reference: str
    expected_amount_minor: int
    currency: str = "ZAR"

    def __post_init__(self):

        reference = self.transaction_reference

        if (
            not isinstance(reference, str)
            or not reference
            or len(reference) > 100
            or not reference.isascii()
            or not all(
                character.isalnum()
                or character in "-_"
                for character in reference
            )
        ):
            raise InvalidTrustedPaystackRequest(
                "Invalid transaction reference."
            )

        amount = self.expected_amount_minor

        if (
            type(amount) is not int
            or amount <= 0
        ):
            raise InvalidTrustedPaystackRequest(
                "Invalid expected payment amount."
            )

        if self.currency != "ZAR":
            raise InvalidTrustedPaystackRequest(
                "Unsupported payment currency."
            )


@dataclass(frozen=True)
class TrustedPaystackVerificationResult:
    transaction_reference: str
    provider_transaction_id: str
    amount: Decimal
    currency: str
    successful: bool

    # This structure represents verification data.
    # Constructing it does not authenticate a payment.
    # It must never be treated as a standalone trust token.


def verify_trusted_paystack_transaction(
    *,
    request: TrustedPaystackVerificationRequest,
) -> TrustedPaystackVerificationResult:
    """
    Production verification boundary.

    No caller-controlled HTTP transport or secret key is accepted.

    Verification is deliberately unavailable until a trusted,
    server-controlled Paystack implementation is connected.
    """

    if not isinstance(
        request,
        TrustedPaystackVerificationRequest,
    ):
        raise InvalidTrustedPaystackRequest(
            "Invalid verification request."
        )

    raise TrustedPaystackVerificationUnavailable(
        "Trusted Paystack verification is not configured."
    )
