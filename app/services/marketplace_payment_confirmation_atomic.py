"""
CANDY Marketplace — Atomic Payment Confirmation Service

Development status:
    DISABLED — NOT PRODUCTION READY.

This module defines a future payment confirmation boundary.

It must not:
    - Trust buyer-reported payment success.
    - Treat arbitrary evidence objects as authenticated.
    - Update payment records without trusted verification.
    - Mark orders paid outside an atomic transaction.
    - Perform network calls during module import.

Existing payment routes and services remain unchanged.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional


class AtomicPaymentConfirmationError(Exception):
    """Base error for payment confirmation."""


class AtomicPaymentConfirmationUnavailable(
    AtomicPaymentConfirmationError
):
    """Payment confirmation is not available."""


class AtomicPaymentConfirmationRejected(
    AtomicPaymentConfirmationError
):
    """Payment confirmation failed validation."""


@dataclass(frozen=True)
class PaymentConfirmationRequest:
    payment_id: int
    order_id: int
    buyer_id: int
    provider: str
    transaction_reference: str


@dataclass(frozen=True)
class AuthenticatedPaymentResult:
    provider: str
    transaction_reference: str
    provider_reference: str
    amount: Decimal
    currency: str
    successful: bool


@dataclass(frozen=True)
class AtomicPaymentConfirmationResult:
    confirmed: bool
    payment_id: int
    order_id: int
    transaction_reference: str
    status: str


def validate_confirmation_request(request):
    """
    Validate the structure of a confirmation request.

    This does not authenticate a payment provider.
    """

    if not isinstance(
        request,
        PaymentConfirmationRequest
    ):
        raise AtomicPaymentConfirmationRejected(
            "Invalid confirmation request."
        )

    for value in (
        request.payment_id,
        request.order_id,
        request.buyer_id,
    ):
        if type(value) is not int or value <= 0:
            raise AtomicPaymentConfirmationRejected(
                "Invalid payment or order identity."
            )

    if request.provider not in {
        "paystack",
        "payfast",
    }:
        raise AtomicPaymentConfirmationRejected(
            "Unsupported payment provider."
        )

    reference = request.transaction_reference

    if (
        not isinstance(reference, str)
        or not reference.strip()
        or len(reference) > 100
    ):
        raise AtomicPaymentConfirmationRejected(
            "Invalid transaction reference."
        )

    return request


def confirm_marketplace_payment_atomic(
    *,
    request,
    authenticated_result=None,
    enabled=False,
):
    """
    Future atomic payment confirmation entry point.

    SECURITY:

    This function is intentionally disabled.

    The enabled argument does not activate confirmation.

    A future implementation must independently verify
    the payment provider and use an atomic database
    transaction with appropriate locking.

    No database or network operations occur here.
    """

    if enabled is not False:
        raise AtomicPaymentConfirmationUnavailable(
            "Atomic payment confirmation is not configured."
        )

    validate_confirmation_request(request)

    raise AtomicPaymentConfirmationUnavailable(
        "Atomic payment confirmation is not configured."
    )
