from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Customer, Order, OrderItem, utc_now
from app.schemas import OrderCreate, OrderOut, RecentOrderOut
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


@router.get("/recent", response_model=list[RecentOrderOut])
def recent_orders(
    limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)
) -> list[RecentOrderOut]:
    """The most recent orders across all customers, for the support dashboard."""
    stmt = select(Order).order_by(Order.created_at.desc(), Order.id.desc()).limit(limit)
    return [
        RecentOrderOut(
            id=order.id,
            customer_name=order.customer.name,
            status=order.status,
            total_cents=order.total_cents,
            created_at=order.created_at,
        )
        for order in db.scalars(stmt)
    ]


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
