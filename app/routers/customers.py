from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Customer, Order, OrderItem
from app.schemas import CustomerCreate, CustomerOut, CustomerSummary, OrderOut

router = APIRouter(prefix="/customers", tags=["customers"])


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)) -> Customer:
    existing = db.scalar(select(Customer).where(Customer.email == payload.email))
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "email already registered")
    customer = Customer(name=payload.name, email=payload.email)
    db.add(customer)
    db.commit()
    return customer


@router.get("/{customer_id}/orders", response_model=list[OrderOut])
def list_customer_orders(customer_id: int, db: Session = Depends(get_db)) -> list[Order]:
    if db.get(Customer, customer_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "customer not found")
    stmt = (
        select(Order)
        .where(Order.customer_id == customer_id)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc(), Order.id.desc())
    )
    return list(db.scalars(stmt))


@router.get("/{customer_id}/summary", response_model=CustomerSummary)
def customer_summary(customer_id: int, db: Session = Depends(get_db)) -> CustomerSummary:
    if db.get(Customer, customer_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "customer not found")
    orders = db.scalars(select(Order).where(Order.customer_id == customer_id)).all()

    total_items = 0
    for order in orders:
        items = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
        total_items += sum(item.quantity for item in items)

    return CustomerSummary(
        customer_id=customer_id,
        order_count=len(orders),
        total_items=total_items,
        total_spent_cents=sum(order.total_cents for order in orders),
    )
