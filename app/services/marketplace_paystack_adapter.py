"""
BLACKPILL_PAYSTACK_ADAPTER_V1

Future Paystack verification adapter.

SECURITY:
- No network requests.
- No API credentials.
- No database connections.
- No payment confirmation.
"""


from .marketplace_trusted_provider_interface import (
    TrustedProviderVerificationUnavailable,
)


class PaystackVerificationAdapter:
    """
    Future authenticated Paystack verification adapter.

    This implementation deliberately rejects all requests.
    """

    provider = "paystack"

    def verify_transaction(
        self,
        *,
        transaction_reference: str,
    ):
        """
        Future server-side Paystack verification.

        Never trust client-submitted payment status.

        Real provider authentication is not implemented.
        """

        raise TrustedProviderVerificationUnavailable(
            "Paystack authentication is not configured."
        )
