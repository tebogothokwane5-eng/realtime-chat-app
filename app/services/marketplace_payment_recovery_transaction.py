"""
BLACKPILL_PAYMENT_RECOVERY_TRANSACTION_PROTOTYPE_V1

Read-only SQLAlchemy recovery prototype.

Not integrated into Flask routes.
Does not initialize or confirm payments.
"""

from dataclasses import dataclass

from sqlalchemy import select

from .marketplace_payment_initialization_recovery import (
    PaymentInitializationRecoveryError,
    inspect_pending_payment_recovery,
)


@dataclass(frozen=True)
class RecoveryResult:
    recovered: bool
    status: str
    payment_id: int | None = None
    transaction_reference: str | None = None


def recover_pending_payment(
    *,
    session,
    order_model,
    payment_model,
    order_id,
    buyer_id,
):
    """
    Attempt read-only recovery after an uncertain transaction.

    The caller must provide an isolated, appropriate SQLAlchemy
    session and must not automatically retry payment creation.
    """

    if (
        type(order_id) is not int
        or order_id <= 0
        or type(buyer_id) is not int
        or buyer_id <= 0
    ):
        return RecoveryResult(
            recovered=False,
            status="invalid_request",
        )

    try:
        session.rollback()
    except Exception:
        return RecoveryResult(
            recovered=False,
            status="rollback_failed",
        )

    result = RecoveryResult(
        recovered=False,
        status="recovery_unavailable",
    )

    try:
        order = session.execute(
            select(order_model)
            .where(
                order_model.id == order_id,
                order_model.buyer_id == buyer_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()

        if order is None:
            result = RecoveryResult(
                recovered=False,
                status="order_unavailable",
            )

        else:
            payments = session.execute(
                select(payment_model)
                .where(
                    payment_model.order_id == order_id,
                    payment_model.buyer_id == buyer_id,
                    payment_model.provider == "test_manual",
                    payment_model.status == "pending",
                )
                .order_by(payment_model.id.desc())
                .limit(2)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalars().all()

            if not payments:
                result = RecoveryResult(
                    recovered=False,
                    status="outcome_unknown",
                )

            elif len(payments) != 1:
                result = RecoveryResult(
                    recovered=False,
                    status="duplicate_pending_payments",
                )

            else:
                payment = payments[0]

                decision = inspect_pending_payment_recovery(
                    payment=payment,
                    order=order,
                    buyer_id=buyer_id,
                )

                result = RecoveryResult(
                    recovered=decision.reusable,
                    status=decision.state,
                    payment_id=decision.payment_id,
                    transaction_reference=(
                        decision.transaction_reference
                    ),
                )

    except PaymentInitializationRecoveryError:
        result = RecoveryResult(
            recovered=False,
            status="validation_failed",
        )

    except Exception:
        result = RecoveryResult(
            recovered=False,
            status="recovery_unavailable",
        )

    finally:
        try:
            session.rollback()
        except Exception:
            result = RecoveryResult(
                recovered=False,
                status="cleanup_failed",
            )

    return result
