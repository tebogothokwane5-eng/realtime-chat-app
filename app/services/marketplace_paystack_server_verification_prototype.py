"""
BLACKPILL_PAYSTACK_SERVER_VERIFICATION_PROTOTYPE_V1

Isolated Paystack server-verification prototype.

NOT PRODUCTION PAYMENT AUTHENTICATION.

- No database access.
- No environment access.
- No default network client.
- No real credentials required.
- No payment confirmation.
- Only explicit simulated HTTP clients.
- Results must never authorize financial state changes.
"""

from dataclasses import dataclass

from app.services.marketplace_paystack_response_validator import (
    validate_paystack_response,
    PaystackResponseValidationError,
)


class PaystackServerVerificationError(RuntimeError):
    pass


@dataclass(frozen=True)
class SimulatedServerVerificationResult:
    reference: str
    provider_transaction_id: str
    amount_minor: int
    currency: str
    successful: bool


class IsolatedPaystackServerVerifier:

    ENDPOINT = "https://api.paystack.co/transaction/verify/"
    TIMEOUT = 10

    def __init__(self, *, test_secret_key, simulated_session):

        if (
            not isinstance(test_secret_key, str)
            or not test_secret_key.startswith("sk_test_")
            or len(test_secret_key) <= len("sk_test_")
            or not test_secret_key.isascii()
            or not test_secret_key.isprintable()
            or any(c.isspace() for c in test_secret_key)
        ):
            raise PaystackServerVerificationError(
                "Only explicit test credentials are accepted."
            )

        if (
            simulated_session is None
            or not callable(getattr(simulated_session, "get", None))
        ):
            raise PaystackServerVerificationError(
                "Explicit simulated session required."
            )

        self._test_secret_key = test_secret_key
        self._session = simulated_session

    def verify_simulated(
        self,
        *,
        expected_reference,
        expected_amount_minor,
    ):

        if (
            not isinstance(expected_reference, str)
            or not expected_reference
            or len(expected_reference) > 100
            or any(
                not (
                    c.isascii()
                    and (c.isalnum() or c in "-_.")
                )
                for c in expected_reference
            )
        ):
            raise PaystackServerVerificationError(
                "Invalid expected reference."
            )

        if (
            type(expected_amount_minor) is not int
            or expected_amount_minor <= 0
        ):
            raise PaystackServerVerificationError(
                "Invalid expected amount."
            )

        url = self.ENDPOINT + expected_reference

        headers = {
            "Authorization": "Bearer " + self._test_secret_key,
            "Accept": "application/json",
        }

        try:
            response = self._session.get(
                url,
                headers=headers,
                timeout=self.TIMEOUT,
                allow_redirects=False,
            )

        except Exception as exc:
            raise PaystackServerVerificationError(
                "Simulated provider request failed."
            ) from exc

        if type(getattr(response, "status_code", None)) is not int:
            raise PaystackServerVerificationError(
                "Invalid HTTP response status."
            )

        if response.status_code != 200:
            raise PaystackServerVerificationError(
                "Provider verification request unsuccessful."
            )

        try:
            payload = response.json()

        except Exception as exc:
            raise PaystackServerVerificationError(
                "Invalid provider JSON."
            ) from exc

        try:
            validated = validate_paystack_response(
                response=payload,
                expected_reference=expected_reference,
                expected_amount_minor=expected_amount_minor,
            )

        except PaystackResponseValidationError as exc:
            raise PaystackServerVerificationError(
                "Provider response validation failed."
            ) from exc

        return SimulatedServerVerificationResult(
            reference=validated.reference,
            provider_transaction_id=validated.provider_transaction_id,
            amount_minor=validated.amount_minor,
            currency=validated.currency,
            successful=validated.status == "success",
        )
