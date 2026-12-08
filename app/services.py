"""Business rules for orders, kept free of HTTP concerns so they are easy to test."""

from datetime import datetime, timedelta

from app.models import Order, OrderItem, OrderStatus

FREE_CANCELLATION_WINDOW = timedelta(hours=24)
CANCELLATION_FEE_PERCENT = 10
LATE_CANCELLATION_WINDOW = timedelta(days=7)
LATE_CANCELLATION_FEE_PERCENT = 25


class OrderNotCancellable(Exception):
    pass


def order_total_cents(items: list[OrderItem]) -> int:
    return sum(item.unit_price_cents * item.quantity for item in items)


def compute_refund_cents(order: Order, now: datetime) -> int:
    """Full refund inside the free window; otherwise charge a percentage fee.

    The fee is 10% up to 7 days after the order and 25% after that, rounded half-up to
    the nearest cent using integer arithmetic.
    """
    age = now - order.created_at
    if age > FREE_CANCELLATION_WINDOW:
        fee_percent = CANCELLATION_FEE_PERCENT
    elif age > LATE_CANCELLATION_WINDOW:
        fee_percent = LATE_CANCELLATION_FEE_PERCENT
    else:
        return order.total_cents
    fee_cents = (order.total_cents * fee_percent + 50) // 100
    return order.total_cents - fee_cents


def cancel_order(order: Order, now: datetime) -> None:
    if order.status != OrderStatus.PAID:
        raise OrderNotCancellable(f"order in status '{order.status}' cannot be cancelled")
    order.refund_cents = compute_refund_cents(order, now)
    order.status = OrderStatus.CANCELLED
    order.cancelled_at = now
