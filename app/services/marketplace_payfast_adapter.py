"""
BLACKPILL_PAYFAST_ADAPTER_V1

Future PayFast verification adapter.

SECURITY:
- No network requests.
- No API credentials.
- No database connections.
- No payment confirmation.
"""


from .marketplace_trusted_provider_interface import (
    TrustedProviderVerificationUnavailable,
)


class PayFastVerificationAdapter:
    """
    Future authenticated PayFast verification adapter.

    This implementation deliberately rejects all requests.
    """

    provider = "payfast"

    def verify_transaction(
        self,
        *,
        transaction_reference: str,
    ):
        """
        Future server-side PayFast verification.

        Never trust client-submitted payment status.

        Real provider authentication is not implemented.
        """

        raise TrustedProviderVerificationUnavailable(
            "PayFast authentication is not configured."
        )
