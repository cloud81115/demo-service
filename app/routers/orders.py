from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Customer, Order, OrderItem, utc_now
from app.schemas import BulkCancelIn, OrderCreate, OrderOut
from app.services import OrderNotCancellable, cancel_order, order_total_cents

router = APIRouter(prefix="/orders", tags=["orders"])


def _get_order_or_404(db: Session, order_id: int) -> Order:
    stmt = select(Order).where(Order.id == order_id).options(selectinload(Order.items))
    order = db.scalar(stmt)
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "order not found")
    return order


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderCreate, db: Session = Depends(get_db)) -> Order:
    if db.get(Customer, payload.customer_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "customer not found")
    items = [
        OrderItem(
            product_name=item.product_name,
            unit_price_cents=item.unit_price_cents,
            quantity=item.quantity,
        )
        for item in payload.items
    ]
    order = Order(
        customer_id=payload.customer_id,
        items=items,
        total_cents=order_total_cents(items),
    )
    db.add(order)
    db.commit()
    return order


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)) -> Order:
    return _get_order_or_404(db, order_id)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel(order_id: int, db: Session = Depends(get_db)) -> Order:
    order = _get_order_or_404(db, order_id)
    try:
        cancel_order(order, now=utc_now())
    except OrderNotCancellable as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    db.commit()
    return order


@router.post("/bulk-cancel", response_model=list[OrderOut])
def bulk_cancel(payload: BulkCancelIn, db: Session = Depends(get_db)) -> list[Order]:
    """Cancel several orders at once: either all of them are cancelled, or none.

    Repeated ids are treated as one. Orders are returned in id order.
    """
    order_ids = set(payload.order_ids)
    stmt = (
        select(Order)
        .where(Order.id.in_(order_ids))
        .options(selectinload(Order.items))
        .order_by(Order.id)
    )
    orders = list(db.scalars(stmt))
    if len(orders) != len(order_ids):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "order not found")
    now = utc_now()
    for order in orders:
        try:
            cancel_order(order, now=now)
        except OrderNotCancellable as exc:
            db.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, f"order {order.id}: {exc}") from exc
    db.commit()
    return orders
