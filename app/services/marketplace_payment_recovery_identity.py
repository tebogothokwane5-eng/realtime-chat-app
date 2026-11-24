"""
BLACKPILL_PAYMENT_RECOVERY_IDENTITY_V1

Experimental payment recovery identity validation.

Not integrated into Flask routes.
Does not initialize, retry, confirm, or modify payments.
"""

from dataclasses import dataclass

from .marketplace_payment_initialization_recovery import (
    PaymentInitializationRecoveryError,
    inspect_pending_payment_recovery,
)


class PaymentRecoveryIdentityError(Exception):
    pass


@dataclass(frozen=True)
class IdentityRecoveryDecision:
    matched: bool
    status: str
    payment_id: int | None = None
    transaction_reference: str | None = None


def validate_recovery_identity(
    *,
    payment,
    order,
    buyer_id,
    expected_transaction_reference,
    expected_payment_id=None,
):
    if (
        not isinstance(expected_transaction_reference, str)
        or len(expected_transaction_reference) != 39
        or not expected_transaction_reference.startswith("BP-PAY-")
        or any(
            character not in "0123456789ABCDEF"
            for character in expected_transaction_reference[7:]
        )
    ):
        return IdentityRecoveryDecision(
            matched=False,
            status="invalid_expected_reference",
        )

    if expected_payment_id is not None:
        if (
            type(expected_payment_id) is not int
            or expected_payment_id <= 0
        ):
            return IdentityRecoveryDecision(
                matched=False,
                status="invalid_expected_payment_id",
            )

    try:
        decision = inspect_pending_payment_recovery(
            payment=payment,
            order=order,
            buyer_id=buyer_id,
        )
    except PaymentInitializationRecoveryError:
        return IdentityRecoveryDecision(
            matched=False,
            status="validation_failed",
        )
    except Exception:
        return IdentityRecoveryDecision(
            matched=False,
            status="validation_unavailable",
        )

    if not decision.reusable:
        return IdentityRecoveryDecision(
            matched=False,
            status="payment_not_reusable",
        )

    if decision.transaction_reference != expected_transaction_reference:
        return IdentityRecoveryDecision(
            matched=False,
            status="reference_mismatch",
        )

    if (
        expected_payment_id is not None
        and decision.payment_id != expected_payment_id
    ):
        return IdentityRecoveryDecision(
            matched=False,
            status="payment_id_mismatch",
        )

    return IdentityRecoveryDecision(
        matched=True,
        status="identity_verified",
        payment_id=decision.payment_id,
        transaction_reference=decision.transaction_reference,
    )
