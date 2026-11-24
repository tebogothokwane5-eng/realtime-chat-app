"""
BLACKPILL_PAYMENT_RECOVERY_ISOLATED_SESSION_V1

Experimental isolated SQLAlchemy recovery session.

Not integrated into Flask routes.
Does not initialize, confirm, or retry payments.
"""

from sqlalchemy.orm import Session

from .marketplace_payment_recovery_transaction import (
    RecoveryResult,
    recover_pending_payment,
)


def recover_with_isolated_session(
    *,
    engine,
    order_model,
    payment_model,
    order_id,
    buyer_id,
):
    """
    Inspect a pending payment using a separate SQLAlchemy session.

    The caller must supply a trusted SQLAlchemy engine.

    No payment creation or automatic retry is performed.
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

    if engine is None:
        return RecoveryResult(
            recovered=False,
            status="engine_unavailable",
        )

    try:
        with Session(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
        ) as recovery_session:

            return recover_pending_payment(
                session=recovery_session,
                order_model=order_model,
                payment_model=payment_model,
                order_id=order_id,
                buyer_id=buyer_id,
            )

    except Exception:
        return RecoveryResult(
            recovered=False,
            status="isolated_recovery_failed",
        )
