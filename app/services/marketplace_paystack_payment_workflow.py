"""CANDY Paystack test payment workflow preparation.

Development-only component.

Validates trusted order and payment records before
provider initialization.

This module does not access a database, call Paystack,
register routes, or change payment status.
"""

from dataclasses import dataclass
from decimal import Decimal


class PaymentWorkflowError(Exception):
    pass


class PaymentWorkflowRejected(PaymentWorkflowError):
    pass


@dataclass(frozen=True)
class PaymentWorkflowRequest:
    buyer_id: int
    order_id: int


@dataclass(frozen=True)
class PaymentWorkflowPreparation:
    buyer_id: int
    order_id: int
    amount: Decimal
    amount_minor: int
    currency: str
    provider: str


def prepare_paystack_payment(
    *,
    request,
    order,
):
    """Prepare a Paystack payment using trusted order data."""

    if not isinstance(request, PaymentWorkflowRequest):
        raise PaymentWorkflowRejected(
            "Invalid payment request."
        )

    if (
        type(request.buyer_id) is not int
        or request.buyer_id <= 0
        or type(request.order_id) is not int
        or request.order_id <= 0
    ):
        raise PaymentWorkflowRejected(
            "Invalid buyer or order identifier."
        )

    if order is None:
        raise PaymentWorkflowRejected(
            "Order not found."
        )

    if (
        order.id != request.order_id
        or order.buyer_id != request.buyer_id
    ):
        raise PaymentWorkflowRejected(
            "Order ownership mismatch."
        )

    if order.payment_status != "unpaid":
        raise PaymentWorkflowRejected(
            "Order is not eligible for payment."
        )

    if order.currency != "ZAR":
        raise PaymentWorkflowRejected(
            "Unsupported currency."
        )

    try:
        amount = Decimal(str(order.total_amount))
    except (ValueError, TypeError, ArithmeticError):
        raise PaymentWorkflowRejected(
            "Invalid order amount."
        )

    if (
        not amount.is_finite()
        or amount <= 0
        or amount > Decimal("9999999999.99")
        or amount * 100 != (
            amount * 100
        ).to_integral_value()
    ):
        raise PaymentWorkflowRejected(
            "Invalid order amount."
        )

    return PaymentWorkflowPreparation(
        buyer_id=request.buyer_id,
        order_id=request.order_id,
        amount=amount,
        amount_minor=int(amount * 100),
        currency="ZAR",
        provider="paystack",
    )
