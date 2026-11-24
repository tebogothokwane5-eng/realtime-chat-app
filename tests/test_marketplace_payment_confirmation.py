"""
BLACKPILL_PAYMENT_CONFIRMATION_SECURITY_TESTS_V1

In-memory payment confirmation security tests.

No database connections.
No payment-provider requests.
No financial state changes.
"""

import unittest

from decimal import Decimal
from types import SimpleNamespace

from app.services.marketplace_payment_confirmation import (
    confirm_marketplace_payment,
    validate_payment_confirmation_preflight,
    PaymentConfirmationUnavailable,
    PaymentConfirmationRejected,
)

from app.services.marketplace_payment_provider import (
    TrustedPaymentEvidence,
)


def make_payment(**changes):
    values = {
        "id": 1,
        "order_id": 1,
        "buyer_id": 1,
        "provider": "paystack",
        "transaction_reference": "BP-PAY-TEST123",
        "provider_reference": None,
        "amount": Decimal("149.99"),
        "currency": "ZAR",
        "status": "pending",
    }

    values.update(changes)

    return SimpleNamespace(**values)


def make_order(**changes):
    values = {
        "id": 1,
        "buyer_id": 1,
        "total_amount": Decimal("149.99"),
        "currency": "ZAR",
        "payment_status": "unpaid",
    }

    values.update(changes)

    return SimpleNamespace(**values)


def make_evidence(**changes):
    values = {
        "provider": "paystack",
        "transaction_reference": "BP-PAY-TEST123",
        "provider_reference": "PROVIDER-TEST123",
        "amount": Decimal("149.99"),
        "currency": "ZAR",
        "successful": True,
    }

    values.update(changes)

    return TrustedPaymentEvidence(**values)


class MarketplacePaymentConfirmationSecurityTests(
    unittest.TestCase
):

    def preflight(
        self,
        payment=None,
        order=None,
        evidence=None,
    ):
        return validate_payment_confirmation_preflight(
            payment=payment if payment is not None else make_payment(),
            order=order if order is not None else make_order(),
            evidence=evidence if evidence is not None else make_evidence(),
        )

    def test_confirmation_disabled(self):
        with self.assertRaises(PaymentConfirmationUnavailable):
            confirm_marketplace_payment(payment_id=1)

    def test_fabricated_evidence_cannot_confirm(self):
        with self.assertRaises(PaymentConfirmationUnavailable):
            confirm_marketplace_payment(
                payment_id=1,
                trusted_evidence=make_evidence(),
            )

    def test_manual_payment_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                payment=make_payment(provider="test_manual")
            )

    def test_wrong_buyer_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                payment=make_payment(buyer_id=999)
            )

    def test_wrong_order_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                payment=make_payment(order_id=999)
            )

    def test_wrong_transaction_reference_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                payment=make_payment(
                    transaction_reference="WRONG"
                )
            )

    def test_wrong_provider_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                payment=make_payment(provider="payfast")
            )

    def test_wrong_amount_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                payment=make_payment(
                    amount=Decimal("1.00")
                )
            )

    def test_wrong_currency_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                payment=make_payment(currency="USD")
            )

    def test_failed_provider_evidence_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                evidence=make_evidence(successful=False)
            )

    def test_successful_payment_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                payment=make_payment(status="successful")
            )

    def test_paid_order_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                order=make_order(payment_status="paid")
            )

    def test_wrong_provider_reference_rejected(self):
        with self.assertRaises(PaymentConfirmationRejected):
            self.preflight(
                payment=make_payment(
                    provider_reference="OTHER-REFERENCE"
                )
            )

    def test_valid_preflight_is_not_confirmation(self):
        result = self.preflight()

        self.assertIs(result, True)

        with self.assertRaises(PaymentConfirmationUnavailable):
            confirm_marketplace_payment(
                payment_id=1,
                trusted_evidence=make_evidence(),
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
