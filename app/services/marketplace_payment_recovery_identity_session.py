"""
BLACKPILL_PAYMENT_RECOVERY_IDENTITY_SESSION_V1

Experimental isolated identity-aware recovery.
Not integrated into Flask.
No payment initialization, confirmation, retry, or writes.
"""

from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.orm import Session

from .marketplace_payment_recovery_identity import (
    validate_recovery_identity,
)


@dataclass(frozen=True)
class IdentitySessionResult:
    recovered: bool
    status: str
    payment_id: int | None = None
    transaction_reference: str | None = None


def recover_expected_payment(
    *,
    engine,
    order_model,
    payment_model,
    order_id,
    buyer_id,
    expected_transaction_reference,
    expected_payment_id=None,
):
    if (
        type(order_id) is not int
        or order_id <= 0
        or type(buyer_id) is not int
        or buyer_id <= 0
    ):
        return IdentitySessionResult(False, "invalid_request")

    if engine is None:
        return IdentitySessionResult(False, "engine_unavailable")

    # Validate expected identity before opening a session.
    if (
        not isinstance(expected_transaction_reference, str)
        or len(expected_transaction_reference) != 39
        or not expected_transaction_reference.startswith("BP-PAY-")
        or any(
            char not in "0123456789ABCDEF"
            for char in expected_transaction_reference[7:]
        )
    ):
        return IdentitySessionResult(False, "invalid_expected_reference")

    if expected_payment_id is not None and (
        type(expected_payment_id) is not int
        or expected_payment_id <= 0
    ):
        return IdentitySessionResult(False, "invalid_expected_payment_id")

    try:
        with Session(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
        ) as session:
            result = IdentitySessionResult(False, "recovery_unavailable")

            try:
                order = session.execute(
                    select(order_model).where(
                        order_model.id == order_id,
                        order_model.buyer_id == buyer_id,
                    ).with_for_update()
                ).scalar_one_or_none()

                if order is None:
                    result = IdentitySessionResult(
                        False, "order_unavailable"
                    )
                else:
                    payments = session.execute(
                        select(payment_model).where(
                            payment_model.order_id == order_id,
                            payment_model.buyer_id == buyer_id,
                            payment_model.provider == "test_manual",
                            payment_model.status == "pending",
                        ).order_by(
                            payment_model.id.desc()
                        ).limit(2).with_for_update()
                    ).scalars().all()

                    if not payments:
                        result = IdentitySessionResult(
                            False, "outcome_unknown"
                        )

                    elif len(payments) != 1:
                        result = IdentitySessionResult(
                            False, "duplicate_pending_payments"
                        )

                    else:
                        decision = validate_recovery_identity(
                            payment=payments[0],
                            order=order,
                            buyer_id=buyer_id,
                            expected_transaction_reference=(
                                expected_transaction_reference
                            ),
                            expected_payment_id=expected_payment_id,
                        )

                        result = IdentitySessionResult(
                            recovered=decision.matched,
                            status=decision.status,
                            payment_id=decision.payment_id,
                            transaction_reference=(
                                decision.transaction_reference
                            ),
                        )

            except Exception:
                result = IdentitySessionResult(
                    False, "recovery_unavailable"
                )

            finally:
                try:
                    session.rollback()
                except Exception:
                    result = IdentitySessionResult(
                        False, "cleanup_failed"
                    )

            return result

    except Exception:
        return IdentitySessionResult(
            False, "isolated_recovery_failed"
        )
