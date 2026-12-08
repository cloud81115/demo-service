"""Business rules for orders, kept free of HTTP concerns so they are easy to test."""

from datetime import datetime, timedelta

from app.models import Order, OrderItem, OrderStatus

FREE_CANCELLATION_WINDOW = timedelta(hours=24)
CANCELLATION_FEE_PERCENT = 10


class OrderNotCancellable(Exception):
    pass


def order_total_cents(items: list[OrderItem], discount_percent: int) -> int:
    """Sum of all items minus a percentage discount, rounded half-up to the nearest cent."""
    subtotal = sum(item.unit_price_cents * item.quantity for item in items)
    discount_cents = (subtotal * discount_percent + 50) // 100
    return subtotal - discount_cents


def compute_refund_cents(order: Order, now: datetime) -> int:
    """Full refund inside the free window; otherwise charge a percentage fee.

    The fee is rounded half-up to the nearest cent using integer arithmetic.
    """
    if now - order.created_at <= FREE_CANCELLATION_WINDOW:
        return order.total_cents
    fee_cents = (order.total_cents * CANCELLATION_FEE_PERCENT + 50) // 100
    return order.total_cents - fee_cents


def cancel_order(order: Order, now: datetime) -> None:
    if order.status != OrderStatus.PAID:
        raise OrderNotCancellable(f"order in status '{order.status}' cannot be cancelled")
    order.refund_cents = compute_refund_cents(order, now)
    order.status = OrderStatus.CANCELLED
    order.cancelled_at = now
