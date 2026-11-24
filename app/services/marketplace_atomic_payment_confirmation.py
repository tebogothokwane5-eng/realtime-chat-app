"""
BLACKPILL_ATOMIC_PAYMENT_CONFIRMATION_CONTRACT_V1

Security contract for future atomic payment confirmation.

IMPORTANT:
This module does not confirm payments.
It does not access PostgreSQL.
It does not contact payment providers.
It does not update financial records.
"""

from dataclasses import dataclass


class AtomicPaymentConfirmationError(Exception):
    """Base atomic confirmation exception."""


class AtomicPaymentConfirmationUnavailable(
    AtomicPaymentConfirmationError
):
    """Atomic confirmation is not enabled."""


@dataclass(frozen=True)
class AtomicPaymentConfirmationPlan:
    """
    Required security properties.

    This object documents requirements only.
    It does not authenticate or authorize payments.
    """

    provider_authentication_required: bool = True
    order_first_locking_required: bool = True
    payment_locking_required: bool = True
    buyer_validation_required: bool = True
    reference_validation_required: bool = True
    amount_validation_required: bool = True
    currency_validation_required: bool = True
    pending_payment_required: bool = True
    unpaid_order_required: bool = True
    atomic_commit_required: bool = True
    rollback_required: bool = True
    idempotency_required: bool = True
    uniqueness_protection_required: bool = True
    audit_record_required: bool = True


def get_atomic_confirmation_plan():
    """
    Return the immutable security requirements.

    This function does not enable confirmation.
    """

    return AtomicPaymentConfirmationPlan()


def execute_atomic_payment_confirmation(
    *,
    payment_id,
    transaction_reference,
):
    """
    Reserved future atomic confirmation entry point.

    SECURITY:
    - No database queries.
    - No database writes.
    - No provider requests.
    - No order status updates.
    - No payment status updates.

    Confirmation must remain disabled until trusted
    provider verification and atomic transaction
    handling have been implemented and tested.
    """

    raise AtomicPaymentConfirmationUnavailable(
        "Atomic marketplace payment confirmation "
        "is not implemented."
    )
