from datetime import timedelta

import pytest

from app.models import Order, OrderItem, OrderStatus, utc_now
from app.services import (
    OrderNotCancellable,
    cancel_order,
    compute_refund_cents,
    order_total_cents,
)


def _order(total_cents: int, age: timedelta, status: str = OrderStatus.PAID) -> Order:
    return Order(total_cents=total_cents, created_at=utc_now() - age, status=status)


def test_full_refund_at_exact_window_boundary() -> None:
    order = _order(10_000, age=timedelta(0))

    assert compute_refund_cents(order, now=order.created_at + timedelta(hours=24)) == 10_000


def test_fee_just_after_window() -> None:
    order = _order(10_000, age=timedelta(0))
    now = order.created_at + timedelta(hours=24, seconds=1)

    assert compute_refund_cents(order, now=now) == 9_000


@pytest.mark.parametrize(
    ("total", "expected_refund"),
    [
        (0, 0),
        (5, 4),  # fee 0.5 -> rounds half up to 1
        (4, 4),  # fee 0.4 -> rounds to 0
        (11_997, 10_797),
    ],
)
def test_fee_rounding(total: int, expected_refund: int) -> None:
    order = _order(total, age=timedelta(days=2))

    assert compute_refund_cents(order, now=utc_now()) == expected_refund


def test_cancel_order_sets_fields() -> None:
    order = _order(10_000, age=timedelta(hours=1))
    now = utc_now()

    cancel_order(order, now=now)

    assert order.status == OrderStatus.CANCELLED
    assert order.refund_cents == 10_000
    assert order.cancelled_at == now


@pytest.mark.parametrize("status", [OrderStatus.SHIPPED, OrderStatus.CANCELLED])
def test_cancel_order_rejects_non_paid(status: str) -> None:
    order = _order(10_000, age=timedelta(hours=1), status=status)

    with pytest.raises(OrderNotCancellable):
        cancel_order(order, now=utc_now())
    assert order.refund_cents is None


@pytest.mark.parametrize(
    ("discount_percent", "expected"),
    [
        (0, 13_750),
        (10, 12_375),
        (15, 11_687),  # discount 2062.5 -> rounds half up to 2063
    ],
)
def test_order_total_with_discount(discount_percent: int, expected: int) -> None:
    items = [
        OrderItem(product_name="Desk", unit_price_cents=5_000, quantity=2),
        OrderItem(product_name="Lamp", unit_price_cents=1_250, quantity=3),
    ]

    assert order_total_cents(items, discount_percent) == expected
