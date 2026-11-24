"""
BLACKPILL_PAYSTACK_TEST_ADAPTER_V1

Isolated Paystack verification test adapter.

SECURITY:
- Not registered in the production payment adapter registry.
- No real HTTP client.
- No environment variables.
- No database connections.
- No payment confirmation.
- Accepts only explicit simulated test credentials.
- Returned data is NOT authenticated payment evidence.
"""

from dataclasses import dataclass

from app.services.marketplace_paystack_verification_transport import (
    verify_paystack_transaction_transport,
    PaystackTransportError,
)


class PaystackTestAdapterError(RuntimeError):
    pass


@dataclass(frozen=True)
class SimulatedPaystackVerificationResult:
    provider: str
    transaction_reference: str
    provider_reference: str
    amount_minor: int
    currency: str
    successful: bool


class IsolatedPaystackTestAdapter:

    provider = "paystack"

    def __init__(self, *, http_get, test_secret_key):
        if not callable(http_get):
            raise PaystackTestAdapterError(
                "Explicit simulated HTTP transport required."
            )

        if (
            not isinstance(test_secret_key, str)
            or not test_secret_key.startswith("sk_test_")
        ):
            raise PaystackTestAdapterError(
                "Only explicit test credentials are accepted."
            )

        self._http_get = http_get
        self._test_secret_key = test_secret_key

    def verify_simulated_transaction(
        self,
        *,
        transaction_reference,
        expected_amount_minor,
    ):
        try:
            result = verify_paystack_transaction_transport(
                transaction_reference=transaction_reference,
                expected_amount_minor=expected_amount_minor,
                secret_key=self._test_secret_key,
                http_get=self._http_get,
            )

        except PaystackTransportError as exc:
            raise PaystackTestAdapterError(
                "Simulated verification failed."
            ) from exc

        return SimulatedPaystackVerificationResult(
            provider=self.provider,
            transaction_reference=result.reference,
            provider_reference=result.provider_transaction_id,
            amount_minor=result.amount_minor,
            currency=result.currency,
            successful=result.status == "success",
        )
